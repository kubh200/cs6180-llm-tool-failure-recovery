
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector

tools = RetailTools()
product_id = "P1001"

print("Actual Inventory:")
print(tools.get_inventory(product_id))

print("\nTimeout Test:")
timeout = FaultInjector(
    tools,
    fault_type="timeout",
    fault_rate=1.0
)

print("Call 1:", timeout.get_inventory(product_id))
print("Call 2:", timeout.get_inventory(product_id))

print("\nSilent Fault Test:")
silent = FaultInjector(
    tools,
    fault_type="silent",
    fault_rate=1.0,
    error_magnitude=5
)

print("Call 1:", silent.get_inventory(product_id))
print("Call 2:", silent.get_inventory(product_id))

print("\nIndependent Stock Records:")
print(tools.get_stock_records(product_id))
