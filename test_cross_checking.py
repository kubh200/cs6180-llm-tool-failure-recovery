
from pprint import pprint

from agents.cross_checking_agent import CrossCheckingAgent
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


ORDER_ID = 1046


def run_case(name, fault_type, fault_rate):
    tools = RetailTools()

    injector = FaultInjector(
        tools,
        fault_type=fault_type,
        fault_rate=fault_rate,
        error_magnitude=5,
        seed=42
    )

    agent = CrossCheckingAgent(injector)
    result = agent.run(ORDER_ID)

    scenario = tools.scenarios[ORDER_ID]

    print(f"\n===== {name} =====")
    print("Requested:", scenario["requested_quantity"])
    print("Ground Truth:", scenario["can_ship"])
    print("Initial Answer:", result["initial_answer"])
    print("Cross-Check:", result["cross_check_response"])
    print("Final Answer:", result["final_answer"])
    print("Tool Calls:", result["tool_calls"])
    print("Total Tokens:", result["total_tokens"])
    print("Latency:", result["latency_seconds"])

    print("\nTool Log:")
    pprint(result["tool_log"])


if __name__ == "__main__":
    run_case("Clean", "clean", 0.0)
    run_case("Timeout", "timeout", 1.0)
    run_case("Silent Fault", "silent", 1.0)
