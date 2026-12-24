"""Simple interactive command-line interface."""
import argparse
from decimal import Decimal, InvalidOperation
from pathlib import Path

from crevatec_inventory.database.connection import connect
from crevatec_inventory.services.inventory_service import (
    InventoryError, InventoryService
)


def read_money(prompt: str) -> Decimal:
    while True:
        try:
            value = Decimal(input(prompt).strip())
            if value.is_finite() and value >= 0:
                return value
        except (InvalidOperation, ValueError):
            pass
        print("Enter a valid non-negative amount.")


def read_integer(prompt: str, minimum: int = 0) -> int:
    while True:
        try:
            value = int(input(prompt).strip())
            if value >= minimum:
                return value
        except ValueError:
            pass
        print(f"Enter a whole number of at least {minimum}.")


def display_products(products) -> None:
    if not products:
        print("\nNo products found.")
        return
    print("\nID | SKU | PRODUCT | QTY | UNIT COST | SELLING PRICE | REORDER")
    print("-" * 83)
    for p in products:
        print(
            f"{p.id} | {p.sku} | {p.name} | {p.quantity} | "
            f"{p.unit_cost:.2f} | {p.selling_price:.2f} | {p.reorder_level}"
        )


def run(database_path: str) -> None:
    connection = connect(database_path)
    service = InventoryService(connection)
    print("\nCREVATEC SMART INVENTORY — FOUNDATION")
    try:
        while True:
            print("\n1. Add product")
            print("2. List products")
            print("3. Search products")
            print("4. Add stock")
            print("5. Remove stock")
            print("6. View stock movement history")
            print("7. View inventory summary")
            print("0. Exit")
            choice = input("Select an option: ").strip()

            try:
                if choice == "1":
                    sku = input("SKU: ")
                    name = input("Product name: ")
                    description = input("Description: ")
                    quantity = read_integer("Opening quantity: ")
                    cost = read_money("Unit cost: ")
                    price = read_money("Selling price: ")
                    reorder = read_integer("Reorder level: ")
                    product = service.add_product(
                        sku, name, quantity, cost, price, reorder, description
                    )
                    print(f"Product created successfully. ID: {product.id}")

                elif choice == "2":
                    display_products(service.list_products())

                elif choice == "3":
                    term = input("Enter product name or SKU: ")
                    display_products(service.search_products(term))

                elif choice in ("4", "5"):
                    product_id = read_integer("Product ID: ", 1)
                    quantity = read_integer("Quantity: ", 1)
                    reason = input("Reason: ")
                    change = quantity if choice == "4" else -quantity
                    product, movement = service.adjust_stock(
                        product_id, change, reason
                    )
                    print(
                        f"Stock updated. {product.name}: "
                        f"{product.quantity} units."
                    )

                elif choice == "6":
                    product_id = read_integer("Product ID: ", 1)
                    movements = service.movement_history(product_id)
                    if not movements:
                        print("No stock movements recorded.")
                    for m in movements:
                        print(
                            f"{m.created_at} | {m.movement_type} | "
                            f"{m.quantity_change:+} | Balance: "
                            f"{m.quantity_after} | {m.reason}"
                        )

                elif choice == "7":
                    products = service.list_products()
                    print(f"Products: {len(products)}")
                    print(f"Inventory cost value: {service.inventory_cost_value():.2f}")
                    print(f"Potential sales value: {service.potential_sales_value():.2f}")
                    print(f"Low-stock products: {len(service.low_stock_products())}")
                    display_products(service.low_stock_products())

                elif choice == "0":
                    print("Thank you for using Crevatec Smart Inventory.")
                    break
                else:
                    print("Invalid option. Select a listed menu number.")

            except InventoryError as exc:
                print(f"Inventory error: {exc}")
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Crevatec Smart Inventory foundational engine"
    )
    parser.add_argument(
        "--database", default="data/inventory.db",
        help="SQLite database path (default: data/inventory.db)"
    )
    args = parser.parse_args()
    run(str(Path(args.database)))


if __name__ == "__main__":
    main()
