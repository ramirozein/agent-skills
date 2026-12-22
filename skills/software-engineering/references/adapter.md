# Local observation protocol

The adapter is a trusted test driver. Review it and the application code it exercises before running `check`. The verifier runs the local `business-logic/adapters/run.py` once per batch with the same Python interpreter, `-I -S`, an empty environment and the project root as working directory. This is code execution with the caller's filesystem access. Isolated imports and a timeout do not sandbox the application.

Use the existing local test entry point. A Python adapter can load a reviewed project module by its explicit path with `importlib.util`. For another language, invoke a fixed, reviewed local test executable with an argument list and no shell, passing JSON over standard input. Use only installed project facilities and standard-library glue. Keep commands out of the input data. Avoid automatic setup, downloads and services.

## Inputs

Read one UTF-8 JSON document from standard input. The run token is fresh. Each case starts from an independent initial snapshot. No expected answers are provided.

```json
{"run":"r1","cases":[{"id":"c1","entity":"order1","initial":{"state":"open","payment":"unpaid","buyer":["alice"]},"actions":["ship"]}]}
```

Reset a disposable store per case. Establish the initial state through a fixture, then read the actual stored object. For each action in order, capture the precondition, invoke the real operation, normalize its actual decision to `allow` or `deny`, and re-read the object through an independent observation path. Copy mutable snapshots before subsequent operations. Continue after rejections. Scope all reads to the requested entity and case.

## Outputs

Write exactly one compact JSON object per line on standard output for each case. Echo the run token, case ID and entity unchanged. Each step has exactly four keys. Use the actual operation name and complete flat snapshots, including every declared field and role. Role arrays represent sets of distinct instance IDs. Use integer units and lowercase identifiers as in the model.

```json
{"run":"r1","id":"c1","entity":"order1","steps":[{"action":"ship","before":{"state":"open","payment":"unpaid","buyer":["alice"]},"decision":"deny","after":{"state":"open","payment":"unpaid","buyer":["alice"]}}]}
```

The following loop illustrates the boundary. Supply the project's actual setup, read and invocation functions. The example response above only explains the transport.

```python
import json
import sys
from copy import deepcopy

batch = json.load(sys.stdin)
for case in batch["cases"]:
    entity = case["entity"]
    store = reset_and_seed(entity, case["initial"])
    steps = []
    for action in case["actions"]:
        before = deepcopy(read_snapshot(store, entity))
        decision = perform_operation(store, entity, action)
        after = deepcopy(read_snapshot(store, entity))
        steps.append(dict(action=action, before=before, decision=decision, after=after))
    print(json.dumps(dict(run=batch["run"], id=case["id"], entity=entity, steps=steps)), flush=True)
```

Never import the rules, copy predictions into responses, fabricate a missing read or infer rejection from a crash. Use JSON null for an unavailable decision or snapshot. If a trace stops, return its observed prefix and report adapter failure with a nonzero exit. Emit only synthetic data needed for the comparison. Keep unrelated output off the protocol stream.

## Interpret evidence

A mismatch in the initial snapshot or trace continuity makes that step inconclusive. An out-of-domain value or forbidden link count in a complete result is a violation. A denial accompanied by a forbidden persisted change also fails. A mismatch ends comparison for that trace because later predictions depend on the earlier state. Inspect the first divergence and reproduce it with the same setup and prefix.

Duplicate, missing, stale, malformed or extra evidence, transport failures and resource limits block success. The batch accepts up to 4 MiB of input, 16 MiB of output and 30 seconds of adapter time. Complete independent records can still demonstrate violations. Run identifiers correlate responses but cannot authenticate an adapter. Review its measurements and, where feasible, show that a deliberately faulty implementation in a disposable test copy produces a counterexample.
