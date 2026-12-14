
from agents.baseline_agent import BaselineAgent


class RetryAgent(BaselineAgent):
    def __init__(self, injector, max_retries=3):
        super().__init__(injector)
        self.max_retries = max_retries

    def execute_tool(self, name, arguments):
        # Only retry inventory timeouts.
        # Other tools use normal baseline behavior.
        if name != "get_inventory":
            return super().execute_tool(name, arguments)

        for attempt in range(self.max_retries + 1):
            result = super().execute_tool(name, arguments)

            if result.get("error") != "TIMEOUT":
                return result

        # Return the final error if all attempts fail.
        return result
