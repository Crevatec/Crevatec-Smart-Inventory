"""
*************************************************************************
* PROJECT: Crevatec Smart Inventory
* LEVEL: 04-Expert (SQLite sales analytics and weekly demand forecast)
* POWERED BY CREVATEC | DEVELOPED BY OLAKUNLE SUNDAY OLALEKAN
*************************************************************************
Commands:  report (default) | add NAME QTY PRICE | sell NAME QTY | demo
"""
import argparse
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

from sklearn.linear_model import LinearRegression

DB_FILE = Path(__file__).with_name("crevatec_analytics.db")
MIN_WEEKS = 4


def connect(path=DB_FILE):
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE,
            qty INTEGER NOT NULL CHECK (qty >= 0), price REAL NOT NULL CHECK (price >= 0));
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY, item_id INTEGER NOT NULL REFERENCES items(id),
            qty INTEGER NOT NULL CHECK (qty > 0), unit_price REAL NOT NULL, sold_on TEXT NOT NULL);
    """)
    return conn


def add_item(conn, name, qty, price):
    if not name.strip() or qty < 0 or not 0 <= price < float("inf"):
        raise ValueError("Give a name, and a quantity and price of 0 or more.")
    try:
        with conn:
            conn.execute("INSERT INTO items (name, qty, price) VALUES (?, ?, ?)", (name.strip(), qty, price))
    except sqlite3.IntegrityError:
        raise ValueError("That item already exists.")


def sell(conn, name, qty, on=None):
    if qty <= 0:
        raise ValueError("Sale quantity must be 1 or more.")
    row = conn.execute("SELECT id, price FROM items WHERE name = ?", (name.strip(),)).fetchone()
    if not row:
        raise ValueError("No such item.")
    with conn:
        changed = conn.execute("UPDATE items SET qty = qty - ? WHERE id = ? AND qty >= ?", (qty, row[0], qty))
        if changed.rowcount != 1:
            raise ValueError("Not enough stock.")
        conn.execute("INSERT INTO sales (item_id, qty, unit_price, sold_on) VALUES (?, ?, ?, ?)",
                     (row[0], qty, row[1], (on or date.today()).isoformat()))


def weekly_units(conn, item_id, today=None):
    """Units sold in each complete 7-day block since the first sale, oldest first."""
    today = today or date.today()
    sales = [(date.fromisoformat(d), q) for d, q in
             conn.execute("SELECT sold_on, qty FROM sales WHERE item_id = ?", (item_id,))]
    if not sales:
        return []
    weeks = [0] * (((today - min(d for d, _ in sales)).days + 1) // 7)
    for day, qty in sales:
        back = (today - day).days // 7
        if 0 <= back < len(weeks):
            weeks[len(weeks) - 1 - back] += qty
    return weeks


def predict_next(weeks):
    model = LinearRegression().fit([[i] for i in range(len(weeks))], weeks)
    return max(0.0, float(model.predict([[len(weeks)]])[0]))


def forecast(weeks):
    """Return next-week forecast plus the error on the last known week, or None."""
    if len(weeks) < MIN_WEEKS:
        return None
    past, actual = weeks[:-1], weeks[-1]
    return {"next_week": predict_next(weeks),
            "model_error": abs(predict_next(past) - actual),
            "average_error": abs(sum(past) / len(past) - actual)}


def seed_demo(conn, today=None):
    if conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]:
        raise ValueError("The database already has items, so demo data was not added.")
    today = today or date.today()
    demo = [("Industrial Drill", 60, 500, [1, 2, 1, 2, 3, 2]), ("Safety Helmet", 100, 25, [8, 10, 11, 13, 15, 16]),
            ("Heavy Boots", 60, 120, [9, 8, 8, 7, 7, 6]), ("Work Gloves", 200, 10, [30, 28, 35, 31, 34, 33])]
    for name, qty, price, weeks in demo:
        add_item(conn, name, qty, price)
        for index, units in enumerate(weeks):
            sell(conn, name, units, today - timedelta(days=7 * (len(weeks) - 1 - index)))


def report(conn, chart_file=None, show_chart=True):
    rows = conn.execute("""SELECT i.id, i.name, COALESCE(SUM(s.qty), 0), i.qty,
        COALESCE(SUM(s.qty * s.unit_price), 0), i.qty * i.price
        FROM items i LEFT JOIN sales s ON s.item_id = i.id GROUP BY i.id ORDER BY i.name""").fetchall()
    if not rows:
        print("No items yet. Use 'add', or 'demo' for sample data.")
        return
    print("CREVATEC SALES AUDIT (recorded sales only)")
    print(f"Total revenue: NGN {sum(r[4] for r in rows):,.2f}")
    print(f"Stock value at selling price: NGN {sum(r[5] for r in rows):,.2f}")
    print("\nWEEKLY DEMAND FORECAST (straight-line trend; a rough guide only)")
    print(f"{'ITEM':<20}{'NEXT WEEK':>10}{'STOCK':>8}{'MODEL ERR':>11}{'AVERAGE ERR':>13}")
    for item_id, name, _, qty, _, _ in rows:
        result = forecast(weekly_units(conn, item_id))
        if result is None:
            print(f"{name:<20}  not enough history ({MIN_WEEKS} weeks needed)")
        else:
            print(f"{name:<20}{result['next_week']:>10.1f}{qty:>8}{result['model_error']:>11.1f}{result['average_error']:>13.1f}")
    print("Errors are units missed on the latest week; lower is better.")
    if chart_file or show_chart:
        import matplotlib.pyplot as plt
        plt.style.use("dark_background")
        plt.figure(figsize=(12, 6))
        names, sold, left = [r[1] for r in rows], [r[2] for r in rows], [r[3] for r in rows]
        plt.bar(names, sold, label="Units sold", color="#27AE60")
        plt.bar(names, left, bottom=sold, label="Remaining stock", color="#E74C3C")
        plt.title("Crevatec Inventory: sold and remaining units")
        plt.legend()
        plt.tight_layout()
        plt.savefig(chart_file) if chart_file else plt.show()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Crevatec sales analytics")
    parser.add_argument("command", nargs="?", default="report", choices=["report", "add", "sell", "demo"])
    parser.add_argument("values", nargs="*")
    parser.add_argument("--save-chart", help="write the chart to a file instead of opening a window")
    args = parser.parse_args(argv)
    conn = connect()
    try:
        if args.command == "add":
            name, qty, price = args.values
            add_item(conn, name, int(qty), float(price))
            print("Item added.")
        elif args.command == "sell":
            name, qty = args.values
            sell(conn, name, int(qty))
            print("Sale recorded.")
        elif args.command == "demo":
            seed_demo(conn)
            print("Sample data added. It is made up, for demonstration only.")
        else:
            report(conn, chart_file=args.save_chart)
    except ValueError as error:
        sys.exit(f"Not done: {error}")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
