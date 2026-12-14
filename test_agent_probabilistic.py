
from agents.baseline_agent import BaselineAgent
from agents.retry_agent import RetryAgent
from agents.self_checking_agent import SelfCheckingAgent
from agents.cross_checking_agent import CrossCheckingAgent

from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


PROBABILITY = 0.8
SEED = 42

tools = RetailTools()


def make_injector():
    return FaultInjector(
        tools,
        fault_type="timeout",
        fault_rate=1.0,
        timeout_mode="probabilistic",
        timeout_probability=PROBABILITY,
        seed=SEED
    )


def find_test_orders():
    recoverable = None
    unrecoverable = None

    for scenario in tools.scenarios.values():
        injector = make_injector()
        product_id = scenario["product_id"]

        outcomes = []

        for _ in range(4):
            response = injector.get_inventory(product_id)
            outcomes.append(
                response.get("error") == "TIMEOUT"
            )

        if outcomes[0] and not all(outcomes):
            if recoverable is None:
                recoverable = scenario

        if all(outcomes):
            if unrecoverable is None:
                unrecoverable = scenario

        if recoverable and unrecoverable:
            break

    if recoverable is None or unrecoverable is None:
        raise RuntimeError("Could not find both test cases")

    return recoverable, unrecoverable


agents = {
    "Baseline": BaselineAgent,
    "Retry": RetryAgent,
    "Self-Checking": SelfCheckingAgent,
    "Cross-Checking": CrossCheckingAgent
}


def test_order(label, scenario):
    order_id = scenario["order_id"]

    print(f"\n===== {label}: Order {order_id} =====")
    print("Ground Truth:", scenario["can_ship"])

    for name, agent_class in agents.items():
        injector = make_injector()
        agent = agent_class(injector)

        result = agent.run(order_id)

        print(f"\n{name}")
        print("Answer:", result["final_answer"])
        print("Tool Calls:", result["tool_calls"])
        print("Tokens:", result["total_tokens"])

        inventory_calls = [
            entry for entry in result["tool_log"]
            if entry["tool"] == "get_inventory"
        ]

        print(
            "Inventory outcomes:",
            [
                "TIMEOUT"
                if entry["result"].get("error") == "TIMEOUT"
                else "SUCCESS"
                for entry in inventory_calls
            ]
        )


if __name__ == "__main__":
    recoverable, unrecoverable = find_test_orders()

    test_order("RECOVERABLE TIMEOUT", recoverable)
    test_order("UNRECOVERABLE TIMEOUT", unrecoverable)
