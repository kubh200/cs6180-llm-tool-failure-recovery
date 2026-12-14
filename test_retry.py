
from pprint import pprint

from agents.retry_agent import RetryAgent
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


def run_case(name, fault_type, magnitude=5):
    print(f"\n===== {name} =====")

    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type=fault_type,
        fault_rate=1.0 if fault_type != "clean" else 0.0,
        error_magnitude=magnitude
    )

    agent = RetryAgent(injector, max_retries=3)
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


if __name__ == "__main__":
    run_case("Clean", "clean")
    run_case("Timeout", "timeout")
    run_case("Silent Fault", "silent")
