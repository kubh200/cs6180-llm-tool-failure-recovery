
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


tools = RetailTools()

PROBABILITIES = [0.2, 0.5, 0.8]
MAX_ATTEMPTS = 4


def simulate(probability):
    total_orders = 0
    first_call_timeouts = 0
    recovered = 0
    failed_after_retries = 0
    total_tool_calls = 0

    for scenario in tools.scenarios.values():
        total_orders += 1

        injector = FaultInjector(
            tools,
            fault_type="timeout",
            fault_rate=1.0,
            timeout_mode="probabilistic",
            timeout_probability=probability,
            seed=42
        )

        # Simulate up to 4 inventory requests
        for attempt in range(1, MAX_ATTEMPTS + 1):
            result = injector.get_inventory(
                scenario["product_id"]
            )

            total_tool_calls += 1

            if attempt == 1 and result.get("error") == "TIMEOUT":
                first_call_timeouts += 1

            if result.get("error") != "TIMEOUT":
                recovered += 1
                break

        else:
            failed_after_retries += 1

    return {
        "probability": probability,
        "orders": total_orders,
        "first_timeout_rate": (
            first_call_timeouts / total_orders
        ),
        "success_rate": recovered / total_orders,
        "failed_rate": failed_after_retries / total_orders,
        "avg_calls": total_tool_calls / total_orders
    }


for probability in PROBABILITIES:
    result = simulate(probability)

    print(f"\n===== p={probability} =====")
    print("Orders:", result["orders"])
    print(
        "First-call timeout rate:",
        f"{result['first_timeout_rate']:.2%}"
    )
    print(
        "Success within 4 calls:",
        f"{result['success_rate']:.2%}"
    )
    print(
        "Failed after retries:",
        f"{result['failed_rate']:.2%}"
    )
    print(
        "Average inventory calls:",
        f"{result['avg_calls']:.2f}"
    )
