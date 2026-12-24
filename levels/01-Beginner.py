"""
*************************************************************************
* PROJECT: Crevatec Smart Inventory
* LEVEL: 01-Beginner
* POWERED BY CREVATEC | DEVELOPED BY OLAKUNLE SUNDAY OLALEKAN
*************************************************************************
"""
import json
import math
from pathlib import Path

DATA_FILE = Path(__file__).with_name("inventory.json")


def load_items(path=DATA_FILE):
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save_items(items, path=DATA_FILE):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(items, indent=2), encoding="utf-8")
    temp.replace(path)


def parse_qty(text):
    try:
        value = int(text.strip())
    except ValueError:
        raise ValueError("Quantity must be a whole number.")
    if value < 0:
        raise ValueError("Quantity cannot be negative.")
    return value


def parse_price(text):
    try:
        value = float(text.strip())
    except ValueError:
        raise ValueError("Price must be a number.")
    if not math.isfinite(value) or value < 0:
        raise ValueError("Price must be zero or more.")
    return round(value, 2)


def ask(prompt, parse):
    while True:
        try:
            return parse(input(prompt))
        except ValueError as error:
            print(error)


def parse_name(text):
    if not text.strip():
        raise ValueError("Item name is required.")
    return text.strip()


def inventory_engine(path=DATA_FILE):
    try:
        items = load_items(path)
    except (ValueError, OSError):
        print(f"Could not read {path.name}. Fix or rename it first; nothing was changed.")
        return
    print("=== CREVATEC INVENTORY CORE v1.1 ===")
    while True:
        entry = input("\nCommands: [add] [view] [exit]: ").strip().lower()
        if entry == "add":
            item = {"name": ask("Item: ", parse_name), "qty": ask("Qty: ", parse_qty), "price": ask("Price: ", parse_price)}
            items.append(item)
            save_items(items, path)
            print(f"Record Saved: {item['name']}")
        elif entry == "view":
            print("-" * 40)
            for i in items:
                print(f"{i['name']} | Stock: {i['qty']} | Value: NGN {i['qty'] * i['price']:,.2f}")
            print(f"Total value: NGN {sum(i['qty'] * i['price'] for i in items):,.2f}")
            print("-" * 40)
        elif entry == "exit":
            break
        else:
            print("Unknown command.")


if __name__ == "__main__":
    try:
        inventory_engine()
    except (KeyboardInterrupt, EOFError):
        print("\nClosed.")
