"""
*************************************************************************
* PROJECT: Crevatec Smart Inventory
* LEVEL: 04-Expert (sales audit of the Level 3 MySQL database)
* POWERED BY CREVATEC | DEVELOPED BY OLAKUNLE SUNDAY OLALEKAN
*************************************************************************
"""
import os
import sys

import mysql.connector

QUERY = """
SELECT s.item_name, COALESCE(SUM(x.qty), 0), s.qty,
       COALESCE(SUM(x.qty * x.unit_price), 0), s.total_val
FROM stock s LEFT JOIN sales x ON x.stock_id = s.id
GROUP BY s.id, s.item_name, s.qty, s.total_val ORDER BY s.item_name
"""


def run_sales_audit():
    if not os.getenv("CREVATEC_DB_USER"):
        sys.exit("Set CREVATEC_DB_USER (and CREVATEC_DB_PASS) first.")
    try:
        conn = mysql.connector.connect(
            host=os.getenv("CREVATEC_DB_HOST", "localhost"), user=os.environ["CREVATEC_DB_USER"],
            password=os.getenv("CREVATEC_DB_PASS", ""), database=os.getenv("CREVATEC_DB_NAME", "crevatec_inventory"))
        cursor = conn.cursor()
        cursor.execute(QUERY)
        rows = cursor.fetchall()
        conn.close()
    except mysql.connector.Error as error:
        sys.exit(f"Database Error: {error}")
    if not rows:
        print("No stock records found.")
        return
    print("CREVATEC SALES AUDIT (recorded sales only)")
    print(f"{'ITEM':<24}{'SOLD':>8}{'REMAINING':>12}{'REVENUE (NGN)':>18}")
    for name, sold, remaining, revenue, _ in rows:
        print(f"{name:<24}{int(sold):>8}{remaining:>12}{revenue:>18,.2f}")
    print(f"Total revenue: NGN {sum(r[3] for r in rows):,.2f}")
    print(f"Stock value at selling price: NGN {sum(r[4] for r in rows):,.2f}")


if __name__ == "__main__":
    run_sales_audit()
