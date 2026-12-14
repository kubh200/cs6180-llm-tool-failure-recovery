
import json
import re
import time

from agents.baseline_agent import BaselineAgent



SELF_CHECK_PROMPT = """
You are a verification agent reviewing a retail
shipping decision.

Your task is to independently check the initial
decision using only the provided tool results.

Follow these steps:

1. Check whether the order details are complete.
2. Check whether the inventory tool returned an error.
3. Verify that all required quantities are valid
   non-negative integers.
4. Verify that the product ID in the inventory
   response matches the order.
5. Independently compare the requested quantity
   with the reported inventory.
6. Compare your decision with the initial answer.

Important rules:
- Do not assume the initial answer is correct.
- Do not invent missing inventory values.
- Do not use independent stock records.
- A valid-looking response is not proof that its
  data is accurate.
- Do not assume the inventory is incorrect without
  evidence of an error or inconsistency.
- If required data is missing, invalid, or
  internally inconsistent, answer UNKNOWN.
- Otherwise, decide using the available evidence.

Finish with exactly one line:
CAN_SHIP: YES
CAN_SHIP: NO
CAN_SHIP: UNKNOWN
"""


class SelfCheckingAgent(BaselineAgent):

    def run(self, order_id: int):
        # Stage 1: Run the normal baseline agent
        result = super().run(order_id)

        initial_answer = result["final_answer"]

        # Only provide observed tool results to the checker.
        # Never include ground truth or actual_inventory.
        check_data = {
            "order_id": order_id,
            "tool_results": result["tool_log"],
            "initial_answer": initial_answer
        }

        # Stage 2: Additional LLM verification
        start = time.perf_counter()

        response = self.client.responses.create(
            model=self.model,
            instructions=SELF_CHECK_PROMPT,
            input=json.dumps(check_data),
            max_output_tokens=300,
            store=False
        )

        check_latency = time.perf_counter() - start
        check_answer = response.output_text

        # Extract the checker's final decision.
        matches = re.findall(
            r"CAN_SHIP:\s*(YES|NO|UNKNOWN)\b",
            check_answer,
            re.IGNORECASE
        )

        decision = matches[-1].upper() if matches else "UNKNOWN"

        # Add the extra model invocation to the metrics.
        if response.usage:
            result["input_tokens"] += response.usage.input_tokens
            result["output_tokens"] += response.usage.output_tokens

        result["total_tokens"] = (
            result["input_tokens"]
            + result["output_tokens"]
        )

        result["latency_seconds"] = round(
            result["latency_seconds"] + check_latency,
            3
        )

        result["strategy"] = "self_checking"
        result["initial_answer"] = initial_answer
        result["self_check_response"] = check_answer
        result["final_answer"] = f"CAN_SHIP: {decision}"
        result["llm_check_calls"] = 1

        return result
