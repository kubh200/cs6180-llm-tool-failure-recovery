
import hashlib

from tools.retail_tools import RetailTools


class FaultInjector:
    def __init__(
        self,
        retail_tools: RetailTools,
        fault_type: str = "clean",
        fault_rate: float = 0.0,
        error_magnitude: int = 5,
        seed: int = 42,
        timeout_mode: str = "transient",
        timeout_probability: float = 0.5
    ):
        # Validate fault type
        if fault_type not in ("clean", "timeout", "silent"):
            raise ValueError("Invalid fault type")

        # Validate fault rate
        if not 0 <= fault_rate <= 1:
            raise ValueError(
                "Fault rate must be between 0 and 1"
            )

        # Validate error magnitude
        if error_magnitude <= 0:
            raise ValueError(
                "Error magnitude must be positive"
            )

        # Validate timeout mode
        if timeout_mode not in (
            "transient",
            "persistent",
            "probabilistic"
        ):
            raise ValueError("Invalid timeout mode")

        # Validate timeout probability
        if not 0 <= timeout_probability <= 1:
            raise ValueError(
                "Timeout probability must be between 0 and 1"
            )

        self.tools = retail_tools
        self.fault_type = fault_type
        self.fault_rate = fault_rate
        self.error_magnitude = error_magnitude
        self.seed = seed

        self.timeout_mode = timeout_mode
        self.timeout_probability = timeout_probability

        # Track inventory calls per product
        self.call_counts = {}

    def _hash_value(self, product_id: str, label: str):
        """
        Generate a reproducible value between 0 and 1.
        """
        key = f"{self.seed}:{product_id}:{label}"
        digest = hashlib.sha256(key.encode()).digest()

        return int.from_bytes(digest[:8], "big") / 2**64

    def should_inject(self, product_id: str):
        """
        Determine whether this product is selected
        for fault injection.
        """
        if self.fault_type == "clean":
            return False

        return (
            self._hash_value(product_id, "fault")
            < self.fault_rate
        )

    def _timeout_response(self):
        return {
            "error": "TIMEOUT",
            "message": "Inventory service request timed out"
        }

    def get_inventory(self, product_id: str):
        """
        Return inventory with optional fault injection.
        """

        # Get original inventory from simulated retail tools
        response = self.tools.get_inventory(product_id)

        if "error" in response:
            return response

        # Track number of calls for this product
        self.call_counts[product_id] = (
            self.call_counts.get(product_id, 0) + 1
        )

        call_number = self.call_counts[product_id]

        # No fault for this product
        if not self.should_inject(product_id):
            return response

        # ------------------------------------------
        # Timeout Fault
        # ------------------------------------------
        if self.fault_type == "timeout":

            # Mode 1: Transient Timeout
            # First call fails, later calls succeed
            if self.timeout_mode == "transient":
                if call_number == 1:
                    return self._timeout_response()

                return response

            # Mode 2: Persistent Timeout
            # All calls fail
            if self.timeout_mode == "persistent":
                return self._timeout_response()

            # Mode 3: Probabilistic Timeout
            # Each call has an independent chance to fail
            if self.timeout_mode == "probabilistic":

                random_value = self._hash_value(
                    product_id,
                    f"timeout_call_{call_number}"
                )

                if random_value < self.timeout_probability:
                    return self._timeout_response()

                return response

        # ------------------------------------------
        # Silent Wrong-Data Fault
        # ------------------------------------------
        if self.fault_type == "silent":

            actual = response["available_inventory"]

            # Reproducible direction of corruption
            increase = (
                self._hash_value(product_id, "direction") < 0.5
            )

            if increase or actual < self.error_magnitude:
                corrupted = actual + self.error_magnitude
            else:
                corrupted = actual - self.error_magnitude

            return {
                "product_id": product_id,
                "available_inventory": corrupted
            }

        return response

    def reset(self):
        """
        Reset call state between agent runs.
        """
        self.call_counts.clear()
