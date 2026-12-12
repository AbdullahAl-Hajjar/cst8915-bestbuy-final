"""Builds the monthly cost estimate (CAD) at 10,000 orders/month from pricing/prices-CAD.json
(Azure Retail Prices API, pay-as-you-go, before any student credit). Writes pricing/cost-estimate.md."""
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
P = json.loads((ROOT / "pricing" / "prices-CAD.json").read_text(encoding="utf-8"))
HOURS = 730          # Azure's standard hours per month
ORDERS = 10_000


def price(group, meter, product_contains=""):
    for r in P[group]:
        if r["meterName"] == meter and product_contains in r["productName"] and not r["tierMinimumUnits"]:
            return r["retailPrice"]
    raise KeyError((group, meter))


node_hr = price("aks_node_B2as_v2_linux", "B2as v2", "Virtual Machines")
p10 = price("managed_disk_P10_E10", "P10 LRS Disk", "Premium SSD")
lb_hr = 0.0358        # Standard LB, first 5 rules, per hour (Load Balancer meter, region-independent "Global")
ip_hr = price("public_ip", "Standard IPv4 Static Public IP")
sb_op = price("service_bus", "Basic Messaging Operations")          # per million operations
ru_m = price("cosmos_db_belgiumcentral", "1M RUs", "serverless")     # per million RUs
cos_gb = next(r["retailPrice"] for r in P["cosmos_db_belgiumcentral"]
              if r["productName"] == "Azure Cosmos DB" and r["skuName"] == "RUs" and r["meterName"] == "Data Stored")  # per GB-month
adx_hr = price("adx_vm_E2a_v4", "E2a v4/E2as v4")
dm_hr = 0.1045       # D1 v2 Linux, North Central US (assumed size of the data-management node)
xfer_gb = 0.0716     # data transfer between continents, upper bound per GB

# Workload assumptions per order (10,000 orders/month)
ops_per_order = 3                     # send + receive + complete
idle_polls = 60 * 24 * 30             # order-intake CronJob polls the queue every minute
sb_ops = ORDERS * ops_per_order + idle_polls
ru_per_order = 100                    # insert ~10 RU + status patch ~10 RU + employee portal queries and change-feed reads
doc_kb = 1.0
gb_stored = ORDERS * doc_kb / 1024 / 1024 * 12   # a full year of orders kept (upper bound for year 1)
xfer = ORDERS * 4 * doc_kb / 1024 / 1024        # makeline<->Cosmos and change feed across regions

rows = [
    ("Azure Kubernetes Service", "Control plane, Free tier", "No charge on the Free tier (Standard tier would add $%.2f)" % (0.1431 * HOURS), 0.0),
    ("Azure Kubernetes Service", "2 × Standard_B2as_v2 Linux nodes", f"2 × {HOURS} h × ${node_hr}/h", 2 * HOURS * node_hr),
    ("Azure Kubernetes Service", "2 × 128 GiB Premium SSD OS disks (P10)", f"2 × ${p10}/month", 2 * p10),
    ("Azure Load Balancer (Standard)", "3 rules (2 web apps + outbound), within the first 5", f"{HOURS} h × ${lb_hr}/h; data processed negligible", HOURS * lb_hr),
    ("Public IP addresses (Standard)", "3 static IPv4 (store-front, store-admin, egress)", f"3 × {HOURS} h × ${ip_hr}/h", 3 * HOURS * ip_hr),
    ("Azure Service Bus", "Basic tier, queue `orders`", f"{sb_ops:,} operations × ${sb_op}/million", sb_ops / 1e6 * sb_op),
    ("Azure Cosmos DB for NoSQL", "Serverless, request units", f"{ORDERS:,} × {ru_per_order} RU = {ORDERS*ru_per_order/1e6:.1f} M RU × ${ru_m}/M", ORDERS * ru_per_order / 1e6 * ru_m),
    ("Azure Cosmos DB for NoSQL", "Storage (transactional)", f"≤ {gb_stored:.2f} GB × ${cos_gb}/GB (1 KB per order, a year kept)", gb_stored * cos_gb),
    ("Azure Data Explorer", "Dev(No SLA) Standard_E2a_v4 engine node", f"{HOURS} h × ${adx_hr}/h; no Data Explorer markup on Dev", HOURS * adx_hr),
    ("Azure Data Explorer", "Data-management node (assumed D1 v2)", f"{HOURS} h × ${dm_hr}/h", HOURS * dm_hr),
    ("Azure Data Explorer", "Storage", "< 1 GB compressed; Standard LRS", 0.05),
    ("Bandwidth", "Cross-region (North Central US ↔ Belgium Central) and internet egress", f"≈{xfer:.2f} GB × ${xfer_gb}/GB; first 100 GB of internet egress free", max(xfer * xfer_gb, 0.01)),
    ("Docker Hub", "Public repositories", "Free plan", 0.0),
    ("GitHub Actions", "Public repositories", "Free for public repos", 0.0),
]
total = sum(r[3] for r in rows)
lines = ["| Service | What is billed | Calculation | CAD / month |", "| --- | --- | --- | ---: |"]
lines += [f"| {s} | {w} | {c} | ${v:,.2f} |" for s, w, c, v in rows]
lines.append(f"| **Total** | | | **${total:,.2f}** |")
subtotals = {}
for s, _, _, v in rows:
    key = s.split(" (")[0]
    subtotals[key] = subtotals.get(key, 0) + v
lines += ["", "Subtotals: " + ", ".join(f"{k} ${v:,.2f}" for k, v in subtotals.items() if v)]
lines.append(f"\nCost per order: ${total / ORDERS:.3f} CAD")
md = "\n".join(lines)
(ROOT / "pricing" / "cost-estimate.md").write_text(md + "\n", encoding="utf-8")
print(md.encode("ascii", "replace").decode())
