"""CS6180 full benchmark runner.

Run from the project root:
    python -m experiments.full_benchmark --run-name smoke_v1 --limit-orders 3 --conditions clean timeout_p50 silent_r100_m5 --max-runs 8

The script records one CSV row per run, resumes by run_id, and caps new
paid agent runs using --max-runs (default: 8). No model calls in --dry-run.
"""

import argparse
import csv
import hashlib
import json
import os
import re
import traceback
from collections import defaultdict
from pathlib import Path

from dotenv import load_dotenv

from agents.baseline_agent import BaselineAgent
from agents.retry_agent import RetryAgent
from agents.self_checking_agent import SelfCheckingAgent
from agents.cross_checking_agent import CrossCheckingAgent
from tools.fault_injection import FaultInjector
from tools.retail_tools import RetailTools

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
RESULTS_DIR = ROOT / "results"
SEED = 42
BENCHMARK_VERSION = "1"

STRATEGIES = {
    "baseline": BaselineAgent,
    "retry": RetryAgent,
    "self_checking": SelfCheckingAgent,
    "cross_checking": CrossCheckingAgent,
}


def make_conditions():
    conditions = {
        "clean": {
            "fault_type": "clean", "fault_rate": 0.0,
            "error_magnitude": 5,
            "timeout_mode": "transient", "timeout_probability": 0.5,
        }
    }
    for p in (0.2, 0.5, 0.8):
        conditions[f"timeout_p{int(p * 100)}"] = {
            "fault_type": "timeout", "fault_rate": 1.0,
            "error_magnitude": 5,
            "timeout_mode": "probabilistic", "timeout_probability": p,
        }
    for rate in (0.2, 0.5, 1.0):
        for magnitude in (1, 5, 15):
            conditions[f"silent_r{int(rate * 100)}_m{magnitude}"] = {
                "fault_type": "silent", "fault_rate": rate,
                "error_magnitude": magnitude,
                "timeout_mode": "transient", "timeout_probability": 0.5,
            }
    return conditions


CONDITIONS = make_conditions()

FIELDS = [
    "run_id", "run_name", "benchmark_version", "model", "dataset_hash",
    "seed", "order_id", "category", "condition_id", "strategy",
    "fault_type", "fault_rate", "timeout_mode", "timeout_probability",
    "error_magnitude", "requested", "actual_inventory", "expected",
    "predicted", "status", "correct", "abstained", "false_approval",
    "false_rejection", "fault_observed", "decision_flip",
    "first_inventory_outcome", "inventory_calls", "tool_calls",
    "input_tokens", "output_tokens", "total_tokens", "latency_seconds",
    "error",
]


def decision_from_text(answer):
    matches = re.findall(
        r"\bCAN_SHIP:\s*(YES|NO|UNKNOWN)\b",
        str(answer),
        flags=re.IGNORECASE,
    )
    return matches[-1].upper() if matches else "INVALID"


def canonical_hash(obj):
    serialized = json.dumps(
        obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]


def choose_scenarios(tools, limit):
    scenarios = sorted(
        tools.scenarios.values(), key=lambda s: int(s["order_id"])
    )
    if limit is None or limit >= len(scenarios):
        return scenarios

    # Balanced small samples: cycle through the three inventory categories.
    buckets = defaultdict(list)
    for scenario in scenarios:
        buckets[str(scenario["category"]).lower()].append(scenario)

    # Keep the known decision-flipping case in the small insufficient sample.
    if "insufficient" in buckets:
        buckets["insufficient"].sort(
            key=lambda s: (int(s["order_id"]) != 1046, int(s["order_id"]))
        )

    selected = []
    while len(selected) < limit:
        added = False
        for category in ("sufficient", "insufficient", "exact"):
            if buckets[category] and len(selected) < limit:
                selected.append(buckets[category].pop(0))
                added = True
        if not added:
            break
    return selected


def load_completed(output_path):
    if not output_path.exists():
        return set()
    with output_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != FIELDS:
            raise ValueError(
                f"Existing CSV has unexpected columns: {output_path}. "
                "Use a new --run-name rather than mixing benchmark versions."
            )
        # Errors are also kept, avoiding accidental repeat API charges.
        return {
            row["run_id"] for row in reader
            if row.get("run_id") and row.get("status") in ("ok", "error")
        }


def make_row_base(run_name, dataset_hash, model, seed,
                  scenario, condition_id, strategy):
    config = CONDITIONS[condition_id]
    actual = int(scenario["actual_inventory"])
    requested = int(scenario["requested_quantity"])
    expected = "YES" if actual >= requested else "NO"
    if bool(scenario["can_ship"]) != (actual >= requested):
        raise ValueError(f"Ground truth mismatch for order {scenario['order_id']}")

    identity = {
        "run_name": run_name,
        "benchmark_version": BENCHMARK_VERSION,
        "model": model,
        "dataset_hash": dataset_hash,
        "seed": seed,
        "order_id": int(scenario["order_id"]),
        "condition_id": condition_id,
        "condition": config,
        "strategy": strategy,
    }
    return {
        "run_id": canonical_hash(identity),
        "run_name": run_name,
        "benchmark_version": BENCHMARK_VERSION,
        "model": model,
        "dataset_hash": dataset_hash,
        "seed": seed,
        "order_id": int(scenario["order_id"]),
        "category": scenario["category"],
        "condition_id": condition_id,
        "strategy": strategy,
        **config,
        "requested": requested,
        "actual_inventory": actual,
        "expected": expected,
    }


def execute_one(tools, base):
    injector = FaultInjector(
        tools,
        fault_type=base["fault_type"],
        fault_rate=base["fault_rate"],
        error_magnitude=base["error_magnitude"],
        seed=int(base["seed"]),
        timeout_mode=base["timeout_mode"],
        timeout_probability=base["timeout_probability"],
    )
    agent = STRATEGIES[base["strategy"]](injector)
    result = agent.run(int(base["order_id"]))
    predicted = decision_from_text(result.get("final_answer", ""))
    tool_log = result.get("tool_log", [])
    inventory_entries = [
        entry.get("result", {}) for entry in tool_log
        if entry.get("tool") == "get_inventory"
    ]
    actual = base["actual_inventory"]
    requested = base["requested"]

    first_outcome = "MISSING"
    if inventory_entries:
        first = inventory_entries[0]
        first_outcome = (
            "TIMEOUT" if first.get("error") == "TIMEOUT"
            else "SUCCESS" if "available_inventory" in first
            else "ERROR"
        )

    fault_observed = any(
        entry.get("error") == "TIMEOUT"
        or ("available_inventory" in entry
            and entry["available_inventory"] != actual)
        for entry in inventory_entries
    )
    # Decision flip describes the impact of an incorrect tool value,
    # not whether the model eventually chose the wrong answer.
    decision_flip = any(
        "available_inventory" in entry
        and (entry["available_inventory"] >= requested) != (actual >= requested)
        for entry in inventory_entries
    )

    return {
        **base,
        "predicted": predicted,
        "status": "ok" if predicted != "INVALID" else "error",
        "correct": int(predicted == base["expected"]),
        "abstained": int(predicted == "UNKNOWN"),
        "false_approval": int(base["expected"] == "NO" and predicted == "YES"),
        "false_rejection": int(base["expected"] == "YES" and predicted == "NO"),
        "fault_observed": int(fault_observed),
        "decision_flip": int(decision_flip),
        "first_inventory_outcome": first_outcome,
        "inventory_calls": len(inventory_entries),
        "tool_calls": result["tool_calls"],
        "input_tokens": result["input_tokens"],
        "output_tokens": result["output_tokens"],
        "total_tokens": result["total_tokens"],
        "latency_seconds": result["latency_seconds"],
        "error": "" if predicted != "INVALID" else "Missing CAN_SHIP decision marker",
    }


def parse_args():
    parser = argparse.ArgumentParser(description="Run resumable CS6180 benchmark")
    parser.add_argument("--run-name", default="smoke_v1")
    parser.add_argument("--limit-orders", type=int, default=None)
    parser.add_argument("--conditions", nargs="+", default=list(CONDITIONS))
    parser.add_argument("--strategies", nargs="+", default=list(STRATEGIES))
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument(
        "--max-runs", type=int, default=8,
        help="Maximum NEW API agent runs this invocation; 0 means unlimited",
    )
    parser.add_argument("--confirm-all", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.run_name):
        parser.error("--run-name may contain only letters, digits, '_' or '-'")
    if args.limit_orders is not None and args.limit_orders <= 0:
        parser.error("--limit-orders must be positive")
    if args.max_runs < 0:
        parser.error("--max-runs cannot be negative")
    if args.max_runs == 0 and not (args.dry_run or args.confirm_all):
        parser.error("Unlimited API runs require --confirm-all")
    for condition in args.conditions:
        if condition not in CONDITIONS:
            parser.error(f"Unknown condition {condition}; available: {', '.join(CONDITIONS)}")
    for strategy in args.strategies:
        if strategy not in STRATEGIES:
            parser.error(f"Unknown strategy {strategy}")
    if len(args.conditions) != len(set(args.conditions)):
        parser.error("Duplicate condition")
    if len(args.strategies) != len(set(args.strategies)):
        parser.error("Duplicate strategy")
    return args


def main():
    args = parse_args()
    tools = RetailTools()
    scenarios = choose_scenarios(tools, args.limit_orders)
    # Hash entire dataset, not only the selected sample.
    all_scenarios = sorted(tools.scenarios.values(), key=lambda s: int(s["order_id"]))
    dataset_hash = canonical_hash(all_scenarios)
    model = os.getenv("OPENAI_MODEL", "gpt-6-luna")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output = RESULTS_DIR / f"full_benchmark_{args.run_name}.csv"
    completed = load_completed(output)

    planned = []
    for scenario in scenarios:
        for condition_id in args.conditions:
            for strategy in args.strategies:
                base = make_row_base(
                    args.run_name, dataset_hash, model, args.seed,
                    scenario, condition_id, strategy,
                )
                if base["run_id"] not in completed:
                    planned.append(base)

    total = len(scenarios) * len(args.conditions) * len(args.strategies)
    print(f"Model: {model} | Dataset fingerprint: {dataset_hash}")
    print(f"Run name: {args.run_name}")
    print(f"All combinations in this selection: {total}")
    print(f"Previously recorded: {total - len(planned)}")
    print(f"Remaining new runs: {len(planned)}")
    print(f"Output: {output}")
    if args.dry_run:
        print("DRY RUN: no API calls or CSV changes.")
        for base in planned[:5]:
            print("  ", base["order_id"], base["condition_id"], base["strategy"])
        return

    allowed = len(planned) if args.max_runs == 0 else min(args.max_runs, len(planned))
    if not allowed:
        print("Nothing to run. All selected combinations are recorded.")
        return

    file_exists = output.exists()
    with output.open("a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if not file_exists or output.stat().st_size == 0:
            writer.writeheader()
            handle.flush()
        for index, base in enumerate(planned[:allowed], 1):
            try:
                row = execute_one(tools, base)
            except Exception as exc:
                traceback.print_exc()
                row = {
                    **base,
                    "predicted": "ERROR", "status": "error",
                    "correct": 0, "abstained": 0,
                    "error": f"{type(exc).__name__}: {exc}"[:500],
                }
            writer.writerow({column: row.get(column, "") for column in FIELDS})
            handle.flush()
            print(
                f"[{index}/{allowed}] #{base['order_id']} "
                f"{base['condition_id']} {base['strategy']} "
                f"=> {row['predicted']} "
                f"(expected {base['expected']}, status {row['status']})"
            )

    print(f"Saved {allowed} new rows. Restart with the same command to resume.")
    print("Note: Recorded ERROR rows are not automatically retried; use a new run-name after fixing errors.")


if __name__ == "__main__":
    main()
