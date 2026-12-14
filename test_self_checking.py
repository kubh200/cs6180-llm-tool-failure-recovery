
from pprint import pprint

from agents.self_checking_agent import SelfCheckingAgent
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


ORDER_ID = 1046


def run_case(name, fault_type, fault_rate, magnitude=5):
    print(f"\n===== {name} =====")

    tools = RetailTools()

    injector = FaultInjector(
        tools,
        fault_type=fault_type,
        fault_rate=fault_rate,
        error_magnitude=magnitude,
        seed=42
    )

    agent = SelfCheckingAgent(injector)
    result = agent.run(ORDER_ID)

    scenario = tools.scenarios[ORDER_ID]

    print("Ground Truth:", scenario["can_ship"])
    print("Actual Inventory:", scenario["actual_inventory"])

    print("\nInitial Answer:")
    print(result["initial_answer"])

    print("\nSelf-Check Response:")
    print(result["self_check_response"])

    print("\nFinal Answer:")
    print(result["final_answer"])

    print("\nMetrics:")
    print("Tool Calls:", result["tool_calls"])
    print("Input Tokens:", result["input_tokens"])
    print("Output Tokens:", result["output_tokens"])
    print("Total Tokens:", result["total_tokens"])
    print("Latency:", result["latency_seconds"], "seconds")

    print("\nTool Log:")
    pprint(result["tool_log"])

    return result


if __name__ == "__main__":
    run_case(
        "Clean",
        fault_type="clean",
        fault_rate=0.0
    )

    run_case(
        "Timeout",
        fault_type="timeout",
        fault_rate=1.0
    )

    run_case(
        "Decision-Flipping Silent Fault",
        fault_type="silent",
        fault_rate=1.0,
        magnitude=5
    )
