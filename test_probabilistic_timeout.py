
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


tools = RetailTools()

modes = [
    ("transient", 0.5),
    ("persistent", 0.5),
    ("probabilistic", 0.2),
    ("probabilistic", 0.5),
    ("probabilistic", 0.8),
]

for mode, probability in modes:

    injector = FaultInjector(
        tools,
        fault_type="timeout",
        fault_rate=1.0,
        timeout_mode=mode,
        timeout_probability=probability,
        seed=42
    )

    print(
        f"\n===== {mode.upper()} "
        f"(p={probability}) ====="
    )

    timeout_count = 0

    for attempt in range(1, 11):
        result = injector.get_inventory("P1001")

        if result.get("error") == "TIMEOUT":
            status = "TIMEOUT"
            timeout_count += 1
        else:
            status = "SUCCESS"

        print(f"Attempt {attempt}: {status}")

    print(
        f"Observed timeouts: {timeout_count}/10"
    )
