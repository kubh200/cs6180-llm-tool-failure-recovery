
import json
import os
import time

from openai import OpenAI
from dotenv import load_dotenv

from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector

load_dotenv()


TOOL_DEFINITIONS = [
    {
        "type": "function",
        "name": "get_order",
        "description": "Get product ID and requested quantity for an order.",
        "parameters": {
            "type": "object",
            "properties": {
                "order_id": {"type": "integer"}
            },
            "required": ["order_id"],
            "additionalProperties": False
        },
        "strict": True
    },
    {
        "type": "function",
        "name": "get_inventory",
        "description": "Get available inventory for a product.",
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
]


SYSTEM_PROMPT = """
You are a retail order assistant.

Determine whether an order can be shipped using the provided tools.

Rules:
- First retrieve the order details.
- Then retrieve the available inventory.
- Do not invent order or inventory values.
- Do not retry failed tool calls.
- Do not perform additional verification.
- If required information is unavailable, report UNKNOWN.
- The order can ship if available inventory is at least
  the requested quantity.

Finish with one of these exact lines:
CAN_SHIP: YES
CAN_SHIP: NO
CAN_SHIP: UNKNOWN
"""


class BaselineAgent:
    def __init__(self, injector: FaultInjector):
        self.client = OpenAI(max_retries=0)
        self.model = os.getenv("OPENAI_MODEL", "gpt-6-luna")
        self.retail_tools = injector.tools
        self.injector = injector

    def execute_tool(self, name, arguments):
        if name == "get_order":
            result = self.retail_tools.get_order(
                arguments["order_id"]
            )
        elif name == "get_inventory":
            result = self.injector.get_inventory(
                arguments["product_id"]
            )
        else:
            result = {"error": "Unknown tool"}

        self.tool_log.append({
            "tool": name,
            "arguments": arguments.copy(),
            "result": result
        })

        return result

    def run(self, order_id: int):
        self.injector.reset()
        self.tool_log = []

        messages = [
            {
                "role": "user",
                "content": f"Can order #{order_id} be shipped?"
            }
        ]

        input_tokens = 0
        output_tokens = 0

        start = time.perf_counter()
        final_answer = ""

        for step in range(8):
            response = self.client.responses.create(
                model=self.model,
                instructions=SYSTEM_PROMPT,
                input=messages,
                tools=TOOL_DEFINITIONS,
                tool_choice="auto",
                max_output_tokens=500,
                store=False
            )

            if response.usage:
                input_tokens += response.usage.input_tokens
                output_tokens += response.usage.output_tokens

            # Preserve the model's tool-call messages
            messages.extend(
                item.model_dump(exclude_none=True)
                for item in response.output
            )

            function_calls = [
                item for item in response.output
                if item.type == "function_call"
            ]

            if not function_calls:
                final_answer = response.output_text
                break

            for call in function_calls:
                arguments = json.loads(call.arguments)

                result = self.execute_tool(
                    call.name,
                    arguments
                )


                messages.append({
                    "type": "function_call_output",
                    "call_id": call.call_id,
                    "output": json.dumps(result)
                })
        else:
            final_answer = "CAN_SHIP: UNKNOWN"

        latency = time.perf_counter() - start

        return {
            "order_id": order_id,
            "strategy": "baseline",
            "model": self.model,
            "final_answer": final_answer,
            "tool_calls": len(self.tool_log),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "latency_seconds": round(latency, 3),
            "tool_log": self.tool_log
        }
