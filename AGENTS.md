# Repository instructions

This repository contains portable skills for AI agents. Follow [CONTRIBUTING.md](CONTRIBUTING.md).

- Write in English. Keep the README brief and put task instructions in the relevant skill.
- Use `skills/<name>/SKILL.md`. Match the YAML `name` to the folder and describe when to use the skill in `description`.
- Keep each skill self-contained. Use relative links, local resources and standard-library scripts only.
- Never add telemetry, collect secrets or environment values, or run remote scripts.
- Check affected skills and their links. For script changes, update tests in `tests/` and run `python3 -I -S -m unittest discover -s tests -v` from the repository root.

## Versioning

- Version each skill independently in its `SKILL.md` frontmatter. Start with `metadata.version` set to `"1.0.0"`.
- Bump MAJOR for breaking changes, MINOR for compatible features or PATCH for fixes. Reset lower numbers to zero. Skip formatting-only edits.
- In the same change, update the skill's entry under `Unreleased` in [CHANGELOG.md](CHANGELOG.md). Include its name, exact version and user-visible changes. Preserve released entries.
- For a collection release, move pending entries under a dated `vMAJOR.MINOR.PATCH` heading matching the Git tag. Keep an empty `Unreleased` section above it.
