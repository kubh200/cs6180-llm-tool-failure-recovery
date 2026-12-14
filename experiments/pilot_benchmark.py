
import csv
import re
import traceback
from pathlib import Path

from agents.baseline_agent import BaselineAgent
from agents.retry_agent import RetryAgent
from agents.self_checking_agent import SelfCheckingAgent
from agents.cross_checking_agent import CrossCheckingAgent

from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "results" / "pilot_results.csv"

STRATEGIES = {
    "baseline": BaselineAgent,
    "retry": RetryAgent,
    "self_checking": SelfCheckingAgent,
    "cross_checking": CrossCheckingAgent,
}

CONDITIONS = ["clean", "timeout", "silent"]

FIELDNAMES = [
    "order_id",
    "category",
    "condition",
    "strategy",
    "requested",
    "actual_inventory",
    "observed_inventory",
    "fault_injected",
    "decision_flip",
    "expected",
    "predicted",
    "correct",
    "abstained",
    "tool_calls",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "latency_seconds",
    "error",
]


def parse_decision(answer):
    matches = re.findall(
        r"CAN_SHIP:\s*(YES|NO|UNKNOWN)\b",
        answer,
        re.IGNORECASE,
    )
    return matches[-1].upper() if matches else "UNKNOWN"


def select_scenarios(tools):
    scenarios = list(tools.scenarios.values())
    selected = []

    for category in ["sufficient", "insufficient", "exact"]:
        matches = [
            s for s in scenarios
            if s["category"].lower() == category
        ]

        if category == "insufficient":
            # Include our known decision-flipping case.
            selected.append(tools.scenarios[1046])

            other = next(
                s for s in matches
                if s["order_id"] != 1046
            )
            selected.append(other)
        else:
            selected.extend(matches[:2])

    return selected



def run_experiment(tools, scenario, condition, name, agent_class):
    order_id = scenario["order_id"]

    injector = FaultInjector(
        tools,
        fault_type=condition,
        fault_rate=0.0 if condition == "clean" else 1.0,
        error_magnitude=5,
        seed=42,
    )

    agent = agent_class(injector)
    result = agent.run(order_id)

    expected = "YES" if scenario["can_ship"] else "NO"
    predicted = parse_decision(result["final_answer"])

    # Inspect actual observed inventory from tool logs.
    inventory_results = [
        entry["result"]
        for entry in result["tool_log"]
        if entry["tool"] == "get_inventory"
    ]

    observed = None

    for entry in inventory_results:
        if "available_inventory" in entry:
            observed = entry["available_inventory"]
            break

    actual = scenario["actual_inventory"]
    requested = scenario["requested_quantity"]

    # A true decision flip means the wrong inventory
    # changes the correct YES/NO shipping decision.
    decision_flip = (
        observed is not None
        and (actual >= requested) != (observed >= requested)
    )

    # Track whether a tool fault was observed.
    fault_injected = any(
        entry.get("error") == "TIMEOUT"
        or (
            "available_inventory" in entry
            and entry["available_inventory"] != actual
        )
        for entry in inventory_results
    )

    return {
        "order_id": order_id,
        "category": scenario["category"],
        "condition": condition,
        "strategy": name,
        "requested": requested,
        "actual_inventory": actual,
        "observed_inventory": observed,
        "fault_injected": int(fault_injected),
        "decision_flip": int(decision_flip),
        "expected": expected,
        "predicted": predicted,
        "correct": int(predicted == expected),
        "abstained": int(predicted == "UNKNOWN"),
        "tool_calls": result["tool_calls"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "total_tokens": result["total_tokens"],
        "latency_seconds": result["latency_seconds"],
        "error": "",
    }


def main():
    tools = RetailTools()
    scenarios = select_scenarios(tools)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    total = len(scenarios) * len(CONDITIONS) * len(STRATEGIES)

    # Open once and save each completed run immediately.
    with open(
        OUTPUT, "w", newline="", encoding="utf-8"
    ) as file:
        writer = csv.DictWriter(file, fieldnames=FIELDNAMES)
        writer.writeheader()

        count = 0

        for scenario in scenarios:
            for condition in CONDITIONS:
                for name, agent_class in STRATEGIES.items():
                    count += 1

                    try:
                        row = run_experiment(
                            tools,
                            scenario,
                            condition,
                            name,
                            agent_class,
                        )

                    except Exception as exc:
                        print(traceback.format_exc())

                        row = {
                            "order_id": scenario["order_id"],
                            "category": scenario["category"],
                            "condition": condition,
                            "strategy": name,
                            "expected": (
                                "YES" if scenario["can_ship"] else "NO"
                            ),
                            "predicted": "ERROR",
                            "correct": 0,
                            "abstained": 0,
                            "error": str(exc),
                        }

                    writer.writerow(row)
                    file.flush()

                    print(
                        f"[{count}/{total}] "
                        f"Order {row['order_id']} | "
                        f"{condition} | {name} | "
                        f"Expected: {row['expected']} | "
                        f"Predicted: {row['predicted']} | "
                        f"Correct: {row['correct']}"
                    )

    print(f"\nFinished {total} runs.")
    print(f"Results saved to: {OUTPUT}")


if __name__ == "__main__":
    main()
