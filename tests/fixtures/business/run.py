"""Exercise the project order service in isolation for each input trace."""

import importlib.util
import json
from pathlib import Path
import sys


project = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("orders", project / "orders.py")
orders = importlib.util.module_from_spec(spec)
spec.loader.exec_module(orders)

batch = json.load(sys.stdin)
for case in batch["cases"]:
    service = orders.OrderService()
    entity = case["entity"]
    service.create(entity, case["initial"])
    steps = []
    for action in case["actions"]:
        before = service.read(entity)
        decision = service.perform(entity, action)
        after = service.read(entity)
        steps.append({"action": action, "before": before, "decision": decision, "after": after})
    print(json.dumps({"run": batch["run"], "id": case["id"], "entity": entity, "steps": steps}), flush=True)
