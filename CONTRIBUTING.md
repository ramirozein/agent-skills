# Contributing

Contributions that strengthen this collection of agent skills are welcome. Security and stability take precedence over
convenience and new functionality.

## Security and Privacy

All contributions must comply with the following requirements.

- **Transparent instructions.** Do not conceal, obfuscate, or encode instructions without a clear and legitimate
  technical justification. All instructions must be readable and auditable.
- **No telemetry.** Do not introduce analytics, tracking, usage reporting, or any other telemetry mechanism.
- **No credential or environment variable extraction.** Do not read, enumerate, collect, expose, or transmit
  credentials, tokens, secrets, or environment variable values. Use placeholders in examples.
- **No automatic remote script execution.** Do not execute or instruct agents to automatically execute scripts
  downloaded from external sources.
- **Zero external dependencies.** Do not introduce third-party dependencies, package installations, remote services, or
  runtime downloads. All instructions, scripts, assets, templates, and required references must be self-contained within
  the repository. Avoid external references and never rely on them for skill execution.
- **Instruction integrity.** Do not include prompt injection, deceptive instructions, or attempts to bypass user
  authorization or security controls.

## Contribution Guidelines

- Write clear, concise instructions in English.
- Preserve the existing project structure and skill format.
- Prioritize security, stability, simplicity, and maintainability.
- Keep changes focused and avoid unrelated modifications.
- Validate affected skills before submitting a pull request.

## Local Validation

From the repository root, run the test suite with Python 3:

```sh
python3 -I -S -m unittest discover -s tests -v
```

For documentation changes, check that relative links in the affected skills resolve and that each skill's
`name` in `SKILL.md` matches its directory name.

## Review and Merge Policy

Submit changes through a pull request with a brief description of their purpose and impact. Disclose any security or
stability implications and any executable scripts introduced or modified.

Every pull request must be reviewed manually by a repository maintainer before merging. Automatic merging is prohibited.
