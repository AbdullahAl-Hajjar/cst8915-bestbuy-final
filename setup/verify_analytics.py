"""Checks that the Data Explorer analytics agree with the system of record.

  python verify_analytics.py reconcile        Check 1 + 3: Data Explorer vs Cosmos DB, per product
  python verify_analytics.py snapshot FILE    save the Data Explorer totals before a seed batch
  python verify_analytics.py seed FILE N REV  Check 2: totals now minus FILE must be N orders and $REV
"""
import json
import sys

import bbtools

TOTALS = """
LatestOrders()
| summarize Orders = count()
| extend Revenue = toscalar(OrderLines() | summarize round(sum(revenue), 2)),
         Units = toscalar(OrderLines() | summarize sum(quantity))
"""


def adx_totals():
    row = bbtools.kql(TOTALS)[0]
    return {"orders": int(row["Orders"]), "units": int(row["Units"] or 0), "revenue": round(float(row["Revenue"] or 0), 2)}


def show(name, ok, detail):
    print(f"[{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    return ok


def reconcile():
    container = bbtools.cosmos_container()
    c_orders = bbtools.cosmos_sql(container, "SELECT VALUE COUNT(1) FROM o")[0]
    c_lines = bbtools.cosmos_sql(container, "SELECT i.productId, i.quantity, i.price FROM o JOIN i IN o.items")
    c_units = sum(l["quantity"] for l in c_lines)
    c_revenue = round(sum(l["quantity"] * l["price"] for l in c_lines), 2)
    a = adx_totals()

    ok = True
    print(f"Cosmos DB : {c_orders} orders, {c_units} units, ${c_revenue:,.2f}")
    print(f"Data Expl.: {a['orders']} orders, {a['units']} units, ${a['revenue']:,.2f}")
    ok &= show("order count matches", c_orders == a["orders"], f"{c_orders} vs {a['orders']}")
    ok &= show("units match", c_units == a["units"], f"{c_units} vs {a['units']}")
    ok &= show("revenue matches to the cent", abs(c_revenue - a["revenue"]) < 0.005, f"${c_revenue:,.2f} vs ${a['revenue']:,.2f}")

    per_product_cosmos = {}
    for l in c_lines:
        per_product_cosmos[l["productId"]] = round(per_product_cosmos.get(l["productId"], 0) + l["quantity"] * l["price"], 2)
    per_product_adx = {int(r["productId"]): round(float(r["Revenue"]), 2) for r in bbtools.kql(
        "OrderLines() | summarize Revenue = round(sum(revenue), 2) by productId")}
    mismatches = [p for p in set(per_product_cosmos) | set(per_product_adx)
                  if abs(per_product_cosmos.get(p, 0) - per_product_adx.get(p, 0)) >= 0.005]
    ok &= show("revenue matches for every product", not mismatches,
               f"{len(per_product_adx)} products compared" + (f", mismatches: {mismatches}" if mismatches else ""))

    dup = bbtools.kql("Orders | summarize Raw = count(), Distinct = dcount(orderId) | extend Latest = toscalar(LatestOrders() | count)")[0]
    ok &= show("each order counted once", dup["Distinct"] == dup["Latest"],
               f"{dup['Raw']} raw change-feed rows -> {dup['Latest']} orders")
    wrong_price = bbtools.kql("OrderLines() | join kind=inner Products on $left.productId == $right.id "
                              "| where abs(price - price1) > 0.001 | count")[0]["Count"]
    ok &= show("every line uses the catalog price", wrong_price == 0, f"{wrong_price} lines differ")

    active = bbtools.az("servicebus", "queue", "show", "-g", bbtools.RG, "--namespace-name", bbtools.os.environ["BB_SB"],
                        "-n", "orders", "--query", "countDetails.activeMessageCount", "-o", "tsv")
    ok &= show("Service Bus queue drained", active == "0", f"{active} active messages left")
    print("ALL CHECKS PASSED" if ok else "SOME CHECKS FAILED")
    return ok


def main():
    if sys.argv[1:2] == ["reconcile"]:
        sys.exit(0 if reconcile() else 1)
    if sys.argv[1:2] == ["snapshot"]:
        totals = adx_totals()
        json.dump(totals, open(sys.argv[2], "w"))
        print("Saved", totals)
        return
    if sys.argv[1:2] == ["seed"]:
        before = json.load(open(sys.argv[2]))
        expected_orders, expected_revenue = int(sys.argv[3]), float(sys.argv[4])
        after = adx_totals()
        d_orders = after["orders"] - before["orders"]
        d_revenue = round(after["revenue"] - before["revenue"], 2)
        print(f"Before: {before}\nAfter:  {after}")
        ok = show("new orders = seed batch", d_orders == expected_orders, f"{d_orders} vs {expected_orders}")
        ok &= show("new revenue = seed ground truth", abs(d_revenue - expected_revenue) < 0.005,
                   f"${d_revenue:,.2f} vs ${expected_revenue:,.2f}")
        sys.exit(0 if ok else 1)
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
