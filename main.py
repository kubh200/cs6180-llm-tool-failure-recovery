
from tools.retail_tools import RetailTools


def main():
    tools = RetailTools()

    order = tools.get_order(1001)
    print("Order:", order)

    product_id = order["product_id"]

    inventory = tools.get_inventory(product_id)
    print("Inventory:", inventory)

    records = tools.get_stock_records(product_id)
    print("Stock Records:", records)

    calculated = (
        records["received"]
        - records["reserved"]
        - records["shipped"]
    )

    print("Calculated Inventory:", calculated)

    can_ship = (
        inventory["available_inventory"]
        >= order["requested_quantity"]
    )

    print("Can Ship:", can_ship)


if __name__ == "__main__":
    main()
