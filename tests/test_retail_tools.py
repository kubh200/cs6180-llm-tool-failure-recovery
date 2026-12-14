
import json
from pathlib import Path

from tools.retail_tools import RetailTools


DATA_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "scenarios.json"
)


def test_dataset_size():
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        scenarios = json.load(f)

    assert len(scenarios) == 120


def test_get_order():
    tools = RetailTools()

    order = tools.get_order(1001)

    assert order["order_id"] == 1001
    assert "product_id" in order
    assert "requested_quantity" in order

    # Ground truth must not be exposed
    assert "actual_inventory" not in order
    assert "can_ship" not in order


def test_get_inventory():
    tools = RetailTools()

    order = tools.get_order(1001)
    inventory = tools.get_inventory(order["product_id"])

    assert "available_inventory" in inventory
    assert inventory["available_inventory"] >= 0
    assert "can_ship" not in inventory


def test_stock_records_consistency():
    tools = RetailTools()

    for scenario in tools.scenarios.values():
        records = tools.get_stock_records(
            scenario["product_id"]
        )

        calculated = (
            records["received"]
            - records["reserved"]
            - records["shipped"]
        )

        assert calculated == scenario["actual_inventory"]


def test_invalid_order():
    tools = RetailTools()

    result = tools.get_order(999999)

    assert result == {"error": "Order not found"}


def test_invalid_product():
    tools = RetailTools()

    result = tools.get_inventory("INVALID")

    assert result == {"error": "Product not found"}
