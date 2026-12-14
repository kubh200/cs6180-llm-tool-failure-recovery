
import json
from pathlib import Path


DATA_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "scenarios.json"
)


class RetailTools:
    def __init__(self, data_path=DATA_PATH):
        with open(data_path, "r", encoding="utf-8") as f:
            scenarios = json.load(f)

        self.scenarios = {
            s["order_id"]: s for s in scenarios
        }

        self.products = {
            s["product_id"]: s for s in scenarios
        }

    def get_order(self, order_id: int):
        """Return the requested product and quantity."""
        scenario = self.scenarios.get(order_id)

        if scenario is None:
            return {"error": "Order not found"}

        return {
            "order_id": scenario["order_id"],
            "product_id": scenario["product_id"],
            "requested_quantity": scenario["requested_quantity"]
        }

    def get_inventory(self, product_id: str):
        """Return inventory from the primary inventory API."""
        scenario = self.products.get(product_id)

        if scenario is None:
            return {"error": "Product not found"}

        return {
            "product_id": product_id,
            "available_inventory": scenario["actual_inventory"]
        }

    def get_stock_records(self, product_id: str):
        """Return independent stock records."""
        scenario = self.products.get(product_id)

        if scenario is None:
            return {"error": "Product not found"}

        return {
            "product_id": product_id,
            "received": scenario["stock_records"]["received"],
            "reserved": scenario["stock_records"]["reserved"],
            "shipped": scenario["stock_records"]["shipped"]
        }
