
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


tools = RetailTools()

for mode in ["transient", "persistent"]:

    injector = FaultInjector(
        tools,
        fault_type="timeout",
        fault_rate=1.0,
        error_magnitude=5,
        timeout_mode=mode,
        seed=42
    )

    print(f"\n===== {mode.upper()} =====")

    for attempt in range(1, 5):
        result = injector.get_inventory("P1001")
        print(f"Attempt {attempt}: {result}")
