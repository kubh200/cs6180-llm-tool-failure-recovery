
from tools.retail_tools import RetailTools
from tools.fault_injection import FaultInjector


def test_clean_response():
    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type="clean",
        fault_rate=0.0
    )

    product = "P1001"

    assert injector.get_inventory(product) == (
        tools.get_inventory(product)
    )


def test_timeout_recovery():
    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type="timeout",
        fault_rate=1.0
    )

    first = injector.get_inventory("P1001")
    second = injector.get_inventory("P1001")

    assert first["error"] == "TIMEOUT"
    assert second == tools.get_inventory("P1001")


def test_persistent_silent_fault():
    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=1.0,
        error_magnitude=5
    )

    product = "P1001"

    first = injector.get_inventory(product)
    second = injector.get_inventory(product)
    actual = tools.get_inventory(product)

    assert first == second

    assert abs(
        first["available_inventory"]
        - actual["available_inventory"]
    ) == 5


def test_reproducibility():
    tools = RetailTools()

    a = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=0.5,
        seed=42
    )

    b = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=0.5,
        seed=42
    )

    for scenario in tools.scenarios.values():
        product = scenario["product_id"]

        assert a.get_inventory(product) == (
            b.get_inventory(product)
        )


def test_reset():
    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type="timeout",
        fault_rate=1.0
    )

    assert injector.get_inventory("P1001")["error"] == "TIMEOUT"

    injector.get_inventory("P1001")

    injector.reset()

    assert injector.get_inventory("P1001")["error"] == "TIMEOUT"


def test_invalid_product():
    tools = RetailTools()
    injector = FaultInjector(
        tools,
        fault_type="silent",
        fault_rate=1.0
    )

    result = injector.get_inventory("INVALID")

    assert result == {"error": "Product not found"}
