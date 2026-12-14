
from agents.baseline_agent import BaselineAgent
from agents.retry_agent import RetryAgent
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector

tools = RetailTools()
selected = None

for scenario in tools.scenarios.values():
    injector = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=1.0,
        error_magnitude=5
    )

    product_id = scenario["product_id"]
    faulty_stock = injector.get_inventory(
        product_id
    )["available_inventory"]

    requested = scenario["requested_quantity"]
    actual = scenario["actual_inventory"]

    if (actual >= requested) != (faulty_stock >= requested):
        selected = scenario
        break

if selected is None:
    raise RuntimeError("No decision-flipping case found")

print("Selected Order:", selected["order_id"])
print("Requested:", selected["requested_quantity"])
print("Actual Stock:", selected["actual_inventory"])
print("Faulty Stock:", faulty_stock)
print("Ground Truth:", selected["can_ship"])

for agent_class in [BaselineAgent, RetryAgent]:
    injector = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=1.0,
        error_magnitude=5
    )

    agent = agent_class(injector)
    result = agent.run(selected["order_id"])

    print(f"\n===== {agent_class.__name__} =====")
    print(result["final_answer"])
    print("Tool Calls:", result["tool_calls"])
    print("Total Tokens:", result["total_tokens"])
