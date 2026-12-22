"""Start a neutral workspace, or add a standalone verification tool once the language is known."""

import argparse
from pathlib import Path


ASSETS = Path(__file__).resolve().parents[1] / "assets"


def assets(validation):
    if validation is None:
        return {}
    source = ASSETS / ("business-logic" if validation == "prolog" else "python")
    folders = [ASSETS, source]
    files = [source / "verify.py"]
    if validation == "prolog":
        package = source / "verifier"
        folders.append(package)
        files.extend(sorted(package.glob("*.py")))
        if package / "__init__.py" not in files:
            raise ValueError("Missing verifier package")
    if any(folder.is_symlink() or not folder.is_dir() for folder in folders):
        raise ValueError("Expected local template directories without symlinks")
    if any(path.is_symlink() or not path.is_file() for path in files):
        raise ValueError("Expected regular local Python sources")
    return {path.relative_to(source): path.read_bytes() for path in files}


def create(project, validation):
    if project.is_symlink() or not project.is_dir():
        raise ValueError("Choose an existing project directory without a symlink")
    files = assets(validation)
    root = project / "business-logic"
    if root.exists():
        if not validation or root.is_symlink() or not root.is_dir():
            raise ValueError("Project already contains business-logic")
        if not (root / "specification.md").is_file() or (root / "specification.md").is_symlink():
            raise ValueError("Review the existing directory before adding a verifier")
    else:
        root.mkdir()
        (root / "specification.md").touch(exist_ok=False)

    if any(path.is_symlink() or path.exists() for path in (root / "verify.py", root / "verifier")):
        raise ValueError("A verifier already exists. Preserve the installed tools and project work")
    for name in ("diagrams", "adapters", "reports"):
        folder = root / name
        if folder.is_symlink():
            raise ValueError("Refusing a linked workspace directory")
        if validation or name == "diagrams":
            folder.mkdir(exist_ok=True)
    if validation == "prolog":
        (root / "verifier").mkdir()
    for name, data in files.items():
        with (root / name).open("xb") as stream:
            stream.write(data)
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, metavar="PROJECT")
    parser.add_argument("--validation", choices=("prolog", "python"),
                        help="Add Python tools for the chosen validation language")
    args = parser.parse_args()
    try:
        print(create(args.project, args.validation))
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
