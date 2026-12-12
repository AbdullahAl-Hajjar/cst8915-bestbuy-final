# How we know the analytics result is correct

The Data Explorer result is checked three independent ways. `setup/verify_analytics.py` runs all
three and prints a pass/fail table (see the README for the latest output).

## Check 1: reconcile with the system of record (Cosmos DB)

Cosmos DB is where makeline-service writes every order, so it is the source of truth. The same
totals are computed there with the Cosmos SQL API and must equal the Data Explorer totals
(`02-business-question.kql`, Q3):

```sql
-- number of orders
SELECT VALUE COUNT(1) FROM o
-- units and revenue across all order lines
SELECT SUM(i.quantity) AS units, SUM(i.quantity * i.price) AS revenue FROM o JOIN i IN o.items
-- revenue for one product (repeat for each product ID and compare with Q1)
SELECT VALUE SUM(i.quantity * i.price) FROM o JOIN i IN o.items WHERE i.productId = 8
```

These queries can also be run in the portal: Cosmos DB account → Data Explorer → orderdb/orders.

## Check 2: known-answer test with a controlled batch

1. Stop the always-on virtual customer so nothing else places orders:
   `kubectl -n bestbuy scale deploy/virtual-customer --replicas=0`
2. Record the Data Explorer totals (Q3).
3. Run the seed Job (`Deployment Files/virtual-customer-seed-job.yaml`). When it finishes it logs the
   ground truth it computed itself: `DONE: 500 of 500 orders accepted, accepted revenue $X CAD`.
4. After the order-intake CronJob and the Cosmos DB change feed have caught up (about 2 minutes),
   record Q3 again. The increase in orders must be exactly 500 and the increase in revenue must
   equal `$X` to the cent.

## Check 3: nothing lost or double counted in the pipeline

* The Service Bus queue's active message count is 0 (every order was taken off the queue).
* Every order ID appears once in `LatestOrders()`, even though updated orders have several rows in
  the raw `Orders` table (`Orders | summarize dcount(orderId)` equals `LatestOrders() | count`).
* Each product's revenue in Q1 equals units × catalog price, because every order line uses the
  catalog price (`OrderLines() | join Products on $left.productId == $right.id | where price != price1`
  returns no rows).
