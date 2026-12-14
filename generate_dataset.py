
import json
import random
from pathlib import Path

SEED = 42
SCENARIOS_PER_CATEGORY = 40

rng = random.Random(SEED)

DATA_DIR = Path(__file__).resolve().parent / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

scenarios = []

for category in ["sufficient", "insufficient", "exact"]:
    for i in range(SCENARIOS_PER_CATEGORY):
        order_id = 1001 + len(scenarios)
        product_id = f"P{order_id}"
        requested = rng.randint(2, 20)

        if category == "sufficient":
            inventory = requested + rng.randint(1, 20)
        elif category == "insufficient":
            inventory = rng.randint(0, requested - 1)
        else:
            inventory = requested

        reserved = rng.randint(0, 10)
        shipped = rng.randint(0, 10)
        received = inventory + reserved + shipped

        scenario = {
            "order_id": order_id,
            "product_id": product_id,
            "requested_quantity": requested,
            "actual_inventory": inventory,
            "category": category,
            "can_ship": inventory >= requested,
            "stock_records": {
                "received": received,
                "reserved": reserved,
                "shipped": shipped
            }
        }

        scenarios.append(scenario)

rng.shuffle(scenarios)

# Validate the dataset before saving
assert len(scenarios) == 120
assert len({s["order_id"] for s in scenarios}) == 120

for s in scenarios:
    r = s["stock_records"]
    calculated_stock = r["received"] - r["reserved"] - r["shipped"]

    assert calculated_stock == s["actual_inventory"]
    assert s["can_ship"] == (
        s["actual_inventory"] >= s["requested_quantity"]
    )

output_path = DATA_DIR / "scenarios.json"

with open(output_path, "w", encoding="utf-8") as f:
    json.dump(scenarios, f, indent=2)

print(f"Generated {len(scenarios)} scenarios")
print(f"Saved to {output_path}")

for category in ["sufficient", "insufficient", "exact"]:
    count = sum(s["category"] == category for s in scenarios)
    print(f"{category}: {count}")
