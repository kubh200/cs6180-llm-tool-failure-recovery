
import json
import re
import time

from agents.baseline_agent import BaselineAgent


STOCK_RECORD_TOOL = {
    "type": "function",
    "name": "get_stock_records",
    "description": (
        "Retrieve independent stock movement records "
        "for a product."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "product_id": {"type": "string"}
        },
        "required": ["product_id"],
        "additionalProperties": False
    },
    "strict": True
}


CROSS_CHECK_PROMPT = """
You are verifying a retail shipping decision.

You have an initial answer based on the primary
inventory API.

You must use get_stock_records to independently
verify the available inventory.

Calculate:
available = received - reserved - shipped

Compare the calculated inventory with the primary
inventory API response.

If they disagree, explicitly identify the conflict.
For this experiment, stock records are the trusted
independent source.

Use the verified stock quantity to determine
whether the order can ship.

If reliable information is missing, answer UNKNOWN.

End with exactly one line:
CAN_SHIP: YES
CAN_SHIP: NO
CAN_SHIP: UNKNOWN
"""


class CrossCheckingAgent(BaselineAgent):

    def run(self, order_id: int):
        # Stage 1: Initial baseline execution
        result = super().run(order_id)
        result["initial_answer"] = result["final_answer"]

        start = time.perf_counter()

        messages = [{
            "role": "user",
            "content": json.dumps({
                "order_id": order_id,
                "initial_answer": result["initial_answer"],
                "tool_results": result["tool_log"]
            })
        }]

        # Stage 2: Force one independent stock-record lookup
        response = self.client.responses.create(
            model=self.model,
            instructions=CROSS_CHECK_PROMPT,
            input=messages,
            tools=[STOCK_RECORD_TOOL],
            tool_choice={
                "type": "function",
                "name": "get_stock_records"
            },
            max_output_tokens=300,
            store=False
        )

        self._add_usage(result, response)

        messages.extend(
            item.model_dump(exclude_none=True)
            for item in response.output
        )

        calls = [
            item for item in response.output
            if item.type == "function_call"
            and item.name == "get_stock_records"
        ]

        if len(calls) != 1:
            final_answer = "CAN_SHIP: UNKNOWN"
        else:
            call = calls[0]
            args = json.loads(call.arguments)

            # Only permit the product belonging to this order.
            order = self.retail_tools.get_order(order_id)
            product_id = order.get("product_id")

            if args.get("product_id") != product_id:
                stock_result = {
                    "error": "Product ID mismatch"
                }
            else:
                stock_result = (
                    self.retail_tools.get_stock_records(product_id)
                )

                result["tool_log"].append({
                    "tool": "get_stock_records",
                    "arguments": args,
                    "result": stock_result
                })

            messages.append({
                "type": "function_call_output",
                "call_id": call.call_id,
                "output": json.dumps(stock_result)
            })

            # Stage 3: Generate verified final decision
            final_response = self.client.responses.create(
                model=self.model,
                instructions=CROSS_CHECK_PROMPT,
                input=messages,
                max_output_tokens=300,
                store=False
            )

            self._add_usage(result, final_response)
            final_answer = final_response.output_text

        matches = re.findall(
            r"CAN_SHIP:\s*(YES|NO|UNKNOWN)\b",
            final_answer,
            re.IGNORECASE
        )

        decision = (
            matches[-1].upper()
            if matches else "UNKNOWN"
        )

        result["strategy"] = "cross_checking"
        result["cross_check_response"] = final_answer
        result["final_answer"] = f"CAN_SHIP: {decision}"
        result["tool_calls"] = len(result["tool_log"])
        result["total_tokens"] = (
            result["input_tokens"] + result["output_tokens"]
        )

        result["latency_seconds"] = round(
            result["latency_seconds"]
            + (time.perf_counter() - start),
            3
        )

        return result

    @staticmethod
    def _add_usage(result, response):
        if response.usage:
            result["input_tokens"] += response.usage.input_tokens
            result["output_tokens"] += response.usage.output_tokens
