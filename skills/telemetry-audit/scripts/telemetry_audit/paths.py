"""Classify project paths and define the traversal exclusions."""

from pathlib import Path
import re

EXCLUDE = {".git", ".hg", ".svn", "__pycache__", ".mypy_cache", ".pytest_cache"}
DEPENDENCIES = {"node_modules", "vendor", ".venv", "venv", "site-packages", ".gradle", "Pods"}
SECRETS = {".netrc", ".npmrc", ".pypirc", "id_rsa", "id_ed25519", "credentials", "credentials.json"}
KEY_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks"}


def context(path: Path) -> str:
    name = path.name.lower()
    if name == "skill.md":
        return "skill"
    if name.endswith((".md", ".rst", ".txt")) and not name.startswith("requirements"):
        return "docs"
    if set(path.parts) & {"tests", "test", "fixtures", "__tests__", "examples"} or re.search(
            r"^test_|[._](test|spec)\.", name):
        return "test/example"
    if name.endswith((".lock", ".lockb", "-lock.json", "-lock.yaml")) or name == "go.sum":
        return "lock"
    if set(path.parts) & DEPENDENCIES:
        return "installed"
    if "skills" in path.parts:
        return "skill helper"
    return "project"
