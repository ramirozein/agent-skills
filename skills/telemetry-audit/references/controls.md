# Optional collection controls

Check the installed version and the process that reads each setting using local files. If support is unclear, mark the setting as unverified.

| Scanner ID | Process | Environment setting |
| --- | --- | --- |
| `next` | Next.js CLI | `NEXT_TELEMETRY_DISABLED=1` |
| `astro` | Astro CLI | `ASTRO_TELEMETRY_DISABLED=1` |
| `turbo` | Turborepo CLI | `TURBO_TELEMETRY_DISABLED=1` or `DO_NOT_TRACK=1` |
| `expo` | Expo CLI | `EXPO_NO_TELEMETRY=1` |
| `dotnet` | .NET SDK CLI | `DOTNET_CLI_TELEMETRY_OPTOUT=1` |
| `sam` | AWS SAM CLI | `SAM_CLI_TELEMETRY=0` |
| `skills` | Skills CLI | `DISABLE_TELEMETRY=1` or `DO_NOT_TRACK=1`. Both also suppress remote security audit requests. Explain this trade-off before selecting either. For local skill installation, copying a trusted folder avoids invoking the CLI. |

`DO_NOT_TRACK=1` is a CLI convention independent of the deprecated web Do Not Track header. Do not assume other tools honor it.

## Apply and verify

Generate only the requested assignments with `python3 -I -S /trusted/telemetry-audit/scripts/audit.py --env next turbo`. The output is a preview. It changes neither the project nor the parent shell. Treat generic variables such as `DISABLE_TELEMETRY` as process-specific. Never pipe the output into a shell.

For an authorized change to a Next.js build in a CI workflow, merge this mapping into the existing build step, preserving its other keys.

```yaml
env:
  NEXT_TELEMETRY_DISABLED: "1"
```

Check inherited variables, conflicting inline assignments and wrappers that filter the environment. Verify that the step launching the tool receives the value. Revert by restoring the previous key or removing only the newly added key. The CLI preference leaves independent browser analytics untouched.

## SDK cases

- Record the Sentry JavaScript SDK major version. In v11 and later, `dataCollection` replaces the removed `sendDefaultPii` option. An absent `dataCollection` allows broader collection by default than v10's restrictive default, including user information, cookies, HTTP headers and bodies. Manually supplied user data falls outside `dataCollection`. Review `sendClientReports` and replay settings separately.
- Sentry JavaScript can suppress event delivery with `enabled: false`. For full shutdown of optional instrumentation, conditionally skip initialization and check additional entrypoints. Confirm that required incident reporting is preserved.
- Firebase Analytics on Apple platforms allows a default-off preference through `FIREBASE_ANALYTICS_COLLECTION_ENABLED` in the target's Info.plist. A persisted runtime choice can override it. Check fresh and existing installations separately.
- For a custom collector, trace one representative event through the local wrapper, queue and transport. With a controlled mock, confirm the baseline event reaches the mock. Repeat after disabling, including a flush and restart. If the baseline never reaches the mock, the test is inconclusive.
