# Generate project-specific checks

Choose the smallest reliable independent test of each confirmed rule. Specify the trigger, observable decision, consequential state changes and effects that must remain absent. Keep independent inputs, predicted outcomes and actual observations separate. Forbid a successful empty run, uncovered policies and unobserved required effects. Use explicit negative evidence. Absence of proof is inconclusive.

For a read-only review, use existing tests and sanitized observations within scope. Report any gaps without changing the target. When writing checks, prefer a project-native harness if it already meets these requirements. Otherwise use a standalone workspace. Never treat a diagram, successful compilation or a policy declaration as runtime evidence.

## Choose a language after discovery

Honor the user's choice. Prefer the [finite Prolog subset](model.md) for bounded relational policies, UML structural checks and exhaustive state exploration. Prefer Python for calculations, time windows, custom outcomes and invariants across multiple objects. Neither tool starts with business rules.

Add the selected verifier to a new or previously initialized project from its root. Run one command. Existing verifiers are preserved. Reuse the installed runner on subsequent edits.

```sh
python3 -I -S /path/to/software-engineering/scripts/create.py . --validation python
python3 -I -S /path/to/software-engineering/scripts/create.py . --validation prolog
```

In both modes, write `scenarios.json` from an independent inventory of requirements. Map each stable ID to its statement under `policies`. Use `pending` for unanswered questions and conflicting policy decisions. Keep unrelated policies testable. The third key is `cases` for Python or `processes` for Prolog. Use synthetic data only.

## Python validations

Author the following in `business-logic/` for the [Python verifier](../assets/python/verify.py).

- `scenarios.json` contains a nonempty `cases` array. Each case has a unique printable string `id`, an `inputs` JSON object and a nonempty `policies` list of applicable IDs. Define cases before reading application results. Include positive, negative, exception and boundary cases. Enumerate the Cartesian product for any domain claimed to be exhaustive. Use finite numbers, strings and booleans. Unknown evidence must remain pending.
- `validations.py` defines `predict(inputs)` from independent business requirements. Return a dictionary keyed by exactly the applicable policy IDs. Each value is a nonempty dictionary from observable name to expected scalar value. Record units and the rationale for the calculation beside the rule. Use integer minor units or precise conversions for money.
- `adapters/run.py` defines `observe(inputs)`. Reset disposable state for each call, invoke the real operation, reload persisted state and return a flat dictionary of the measured scalar observables. The keys must cover exactly the combined expected observables. Exceptions and missing data block verification. Return no credentials, tokens, raw logs or personal data.

The runner compares values and types strictly. A boolean cannot stand in for an integer. It runs reviewed local Python code in process. It is not a sandbox. Avoid shared mutable state, calling the prediction logic from the adapter or using a production decision function to predict itself. Model success here means consistent and complete predictions for the enumerated inputs. Independently cross-check examples against the source policy.

## Prolog validations

Generate `model.pl`, `rules.pl` and `scenarios.json` inside the user's `business-logic/` workspace from confirmed requirements. Follow the [bounded model reference](model.md). Run `verify.py` with Python. The evaluator reads the generated `.pl` files as data and needs only the Python standard library. Generate a Python [batch adapter](adapter.md) for application checks using standard input and JSON Lines.

## Run and report

Review local code before execution. Use the project’s existing test facilities, isolated disposable stores, and local substitutes only for external dependencies. If a safe test boundary is unavailable, leave the application verdict pending. Run from the project root.

```sh
python3 -I -S business-logic/verify.py model
python3 -I -S business-logic/verify.py check
```

Run `model` first. Inspect expected outcomes and rule coverage. For an application, run `check` and read the latest `reports/report.md` and `reports/report.json`. Exit 0 is success within the selected scope, 1 an observed violation, and 2 an invalid or inconclusive run. A proven violation can coexist with missing evidence.

Report model and software results separately. Show covered policies and cases, uncovered combinations, missing observations, actual commands and the shortest reproducing trace found for each distinct defect. Verify the test can catch a plausible mistake using a disposable faulty fixture where practical. Never extrapolate to unseen inputs, longer histories, unmeasured effects or other environments.
