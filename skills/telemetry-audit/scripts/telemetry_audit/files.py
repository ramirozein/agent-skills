"""Bounded, read-only traversal. Never import or execute project files."""

from collections.abc import Iterator
import os
from pathlib import Path
import stat

from .models import Skipped, Source
from .paths import DEPENDENCIES, EXCLUDE, KEY_SUFFIXES, SECRETS

MAX_FILE = 2 * 1024 * 1024
MAX_TOTAL = 128 * 1024 * 1024
MAX_FILES = 25_000
MAX_DEPTH = 48


def _is_link(info: os.stat_result) -> bool:
    attributes = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def _stat(path: Path, fd: int | None) -> os.stat_result:
    if fd is None:
        return path.lstat()
    return os.stat(path.name, dir_fd=fd, follow_symlinks=False)


def _read(path: Path, fd: int | None, device: int, budget: int) -> bytes | Skipped:
    if path.name in SECRETS or path.suffix.lower() in KEY_SUFFIXES:
        return Skipped("sensitive file")
    info = _stat(path, fd)
    if _is_link(info) or info.st_dev != device or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return Skipped("link or special file")
    if info.st_size > MAX_FILE:
        return Skipped("large file")
    if info.st_size > budget:
        return Skipped("scan limit reached")

    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    if fd is not None:
        flags |= os.O_NOFOLLOW | os.O_NONBLOCK
    handle = os.open(path.name if fd is not None else path, flags, dir_fd=fd)
    with os.fdopen(handle, "rb") as stream:
        actual = os.fstat(stream.fileno())
        if not os.path.samestat(info, actual) or actual.st_nlink != 1:
            return Skipped("changed file")
        data = stream.read(min(MAX_FILE + 1, budget))
        if len(data) != info.st_size:
            return Skipped("changed file")
        return data


def _entries(root: Path, device: int, excluded_dirs: set[str]) -> Iterator[tuple[Path, int | None] | Skipped]:
    """The directory descriptor is valid until traversal advances."""
    errors = 0

    def on_error(_: OSError) -> None:
        nonlocal errors
        errors += 1

    # Anchor reads to directory descriptors where the platform supports it.
    if hasattr(os, "fwalk") and hasattr(os, "O_NOFOLLOW"):
        walk = os.fwalk(root, onerror=on_error)
    else:
        walk = ((*item, None) for item in os.walk(root, onerror=on_error))

    for folder, dirs, names, fd in walk:
        base = Path(folder)
        relative = base.relative_to(root)
        keep = []
        for name in sorted(dirs):
            if name in excluded_dirs:
                yield Skipped("excluded directory")
                continue
            try:
                entry = _stat(base / name, fd)
            except OSError:
                yield Skipped("unreadable")
                continue
            if _is_link(entry) or entry.st_dev != device or len(relative.parts) >= MAX_DEPTH:
                yield Skipped("link, mount or depth")
            else:
                keep.append(name)
        dirs[:] = keep

        for name in sorted(names):
            yield base / name, fd

    for _ in range(errors):
        yield Skipped("unreadable")


def project_files(
    root: Path,
    include_deps: bool = False,
    *,
    exclude: frozenset[Path] = frozenset(),
) -> Iterator[Source | Skipped]:
    root = root.absolute()
    info = root.lstat()
    if _is_link(info) or not stat.S_ISDIR(info.st_mode):
        raise ValueError("Expected a project directory without links.")

    excluded_dirs = EXCLUDE if include_deps else EXCLUDE | DEPENDENCIES
    budget = MAX_TOTAL
    visited = 0
    for entry in _entries(root, info.st_dev, excluded_dirs):
        if isinstance(entry, Skipped):
            yield entry
            continue
        path, fd = entry
        visited += 1
        if visited > MAX_FILES or budget <= 0:
            yield Skipped("scan limit reached")
            return
        if path in exclude:
            yield Skipped("scanner")
            continue
        try:
            data = _read(path, fd, info.st_dev, budget)
        except OSError:
            yield Skipped("unreadable")
            continue
        if isinstance(data, Skipped):
            yield data
            if data.reason == "scan limit reached":
                return
            continue
        budget -= len(data)
        if b"\0" in data:
            yield Skipped("large or binary")
            continue
        try:
            text = data.decode("utf-8-sig")
        except UnicodeDecodeError:
            yield Skipped("non-UTF-8")
            continue
        yield Source(path.relative_to(root), text)
