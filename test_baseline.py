
from pprint import pprint

from agents.baseline_agent import BaselineAgent
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


def run_case(name, fault_type, fault_rate, magnitude=5):
    print(f"\n===== {name} =====")

    retail_tools = RetailTools()

    injector = FaultInjector(
        retail_tools,
        fault_type=fault_type,
        fault_rate=fault_rate,
        error_magnitude=magnitude
    )

    agent = BaselineAgent(injector)
    result = agent.run(order_id=1001)

    print("Final Answer:")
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
        "Silent Fault",
        fault_type="silent",
        fault_rate=1.0,
        magnitude=5
    )
