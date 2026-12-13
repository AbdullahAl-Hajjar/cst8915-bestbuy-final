# Best Buy Cloud-Native Store: CST8915 Final Project

**Student:** Abdullah Al-Hajjar · **Course:** CST8915 Full-stack Cloud-native Development · **Term:** Fall 2026

A working prototype of an online electronics store for Best Buy. Customers order from a web store,
employees fulfil the orders in an employee portal, and the store manager gets a revenue analysis
from the data the running application produces. Everything runs on **Azure Kubernetes Service**
and uses **Azure Service Bus**, **Azure Cosmos DB** and **Azure Data Explorer** as managed services.
Every application component has its own **GitHub Actions** pipeline that tests it, publishes its
image to Docker Hub and rolls it out on AKS.

**Manager pitch video (up to 15 minutes):** [https://youtu.be/JFMTlDO5Q4s](https://youtu.be/JFMTlDO5Q4s)

---

## Contents

1. [Architecture](#1-architecture)
2. [Application components](#2-application-components)
3. [Retail workflow](#3-retail-workflow)
4. [Business analytics](#4-business-analytics)
5. [Deployment and delivery](#5-deployment-and-delivery)
6. [Azure service choices and trade-offs](#6-azure-service-choices-and-trade-offs)
7. [Monthly cost estimate (CAD)](#7-monthly-cost-estimate-cad)
8. [Deployment instructions](#8-deployment-instructions)
9. [Troubleshooting log](#9-troubleshooting-log)
10. [Starter code reused and what I changed](#10-starter-code-reused-and-what-i-changed)
11. [Generative AI disclosure](#11-generative-ai-disclosure)
12. [References](#12-references)

---

## 1. Architecture

```mermaid
flowchart LR
    customer([Customer browser]) -->|HTTP| sf
    employee([Employee browser]) -->|HTTP| sa
    manager([Store manager]) -->|KQL web UI / dashboard| adx

    subgraph aks["Azure Kubernetes Service (namespace bestbuy, North Central US)"]
        sf["store-front<br/>Vue + nginx<br/>LoadBalancer"]
        sa["store-admin<br/>Vue + nginx<br/>LoadBalancer"]
        os["order-service<br/>Node.js / Fastify"]
        ps["product-service<br/>Rust / Actix"]
        ms["makeline-service<br/>Go / Gin"]
        vc["virtual-customer<br/>Rust (simulated demand)"]
        cj["order-intake<br/>CronJob (every minute)"]
    end

    sf -->|/products| ps
    sf -->|POST /order| os
    sa -->|/products| ps
    sa -->|/makeline/order| ms
    vc --> ps
    vc -->|POST /order| os
    cj -->|GET /order/fetch| ms

    os -->|AMQP 1.0 / TLS<br/>Send-only SAS key| sb[["Azure Service Bus<br/>queue: orders (Basic)"]]
    sb -->|AMQP 1.0 / TLS<br/>Listen-only SAS key| ms
    ms -->|insert / patch| cosmos[("Azure Cosmos DB for NoSQL<br/>orderdb/orders (serverless)<br/>Belgium Central")]
    cosmos -->|change feed<br/>managed identity| adx[("Azure Data Explorer<br/>database bestbuy (Dev SKU)")]

    gh["GitHub Actions<br/>(one pipeline per component)"] -->|push image| hub[("Docker Hub<br/>alha0086/bestbuy-*")]
    gh -->|kubectl set image<br/>namespace-scoped token| aks
    hub -->|pull| aks
```

**How an order flows:** the customer checks out in **store-front** → **order-service** validates the
order, stamps it with `createdAt` and sends it to the **Service Bus** queue `orders` (it only returns
success once the broker has accepted the message) → **makeline-service** takes it off the queue and
writes it to **Cosmos DB** with a new 16-digit order ID and status *Pending* → an employee opens the
order in **store-admin** and clicks *Complete Order*, which sets status *Complete* and `completedAt`
→ the Cosmos DB **change feed** streams every insert and update into **Data Explorer**, where the
manager's question is answered with KQL.

Configuration is in the ConfigMap `bestbuy-config`; the three keys (Service Bus send key, Service
Bus listen key, Cosmos DB key) are in the Secret `bestbuy-secrets`, which is created straight from
Azure and is never committed.

## 2. Application components

Each independently deployable component has its own repository, Docker Hub image and pipeline.

| Component | Purpose | Source code | Docker Hub image | Successful GitHub Actions run |
| --- | --- | --- | --- | --- |
| store-front | Customer web store (Vue, nginx) | [bestbuy-store-front](https://github.com/AbdullahAl-Hajjar/bestbuy-store-front) | [alha0086/bestbuy-store-front](https://hub.docker.com/r/alha0086/bestbuy-store-front) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-store-front/actions/runs/49008825197) |
| store-admin | Employee portal: fulfil orders, manage products (Vue, nginx) | [bestbuy-store-admin](https://github.com/AbdullahAl-Hajjar/bestbuy-store-admin) | [alha0086/bestbuy-store-admin](https://hub.docker.com/r/alha0086/bestbuy-store-admin) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-store-admin/actions/runs/49008772640) |
| order-service | Validates orders and publishes them to Service Bus (Node.js) | [bestbuy-order-service](https://github.com/AbdullahAl-Hajjar/bestbuy-order-service) | [alha0086/bestbuy-order-service](https://hub.docker.com/r/alha0086/bestbuy-order-service) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-order-service/actions/runs/49008724317) |
| makeline-service | Moves orders from Service Bus to Cosmos DB and updates their status (Go) | [bestbuy-makeline-service](https://github.com/AbdullahAl-Hajjar/bestbuy-makeline-service) | [alha0086/bestbuy-makeline-service](https://hub.docker.com/r/alha0086/bestbuy-makeline-service) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-makeline-service/actions/runs/49008720803) |
| product-service | Product catalog API (Rust) | [bestbuy-product-service](https://github.com/AbdullahAl-Hajjar/bestbuy-product-service) | [alha0086/bestbuy-product-service](https://hub.docker.com/r/alha0086/bestbuy-product-service) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-product-service/actions/runs/49009236481) |
| virtual-customer | Simulated customers at the 10,000 orders/month workload (Rust) | [bestbuy-virtual-customer](https://github.com/AbdullahAl-Hajjar/bestbuy-virtual-customer) | [alha0086/bestbuy-virtual-customer](https://hub.docker.com/r/alha0086/bestbuy-virtual-customer) | [run](https://github.com/AbdullahAl-Hajjar/bestbuy-virtual-customer/actions/runs/49011036750) |

Kubernetes-only components (no image of their own), all in [`Deployment Files/`](Deployment%20Files):

| Manifest | What it is |
| --- | --- |
| [`namespace.yaml`](Deployment%20Files/namespace.yaml) | The `bestbuy` namespace |
| [`config-maps.yaml`](Deployment%20Files/config-maps.yaml) | ConfigMap `bestbuy-config`: Service Bus and Cosmos DB endpoints, queue and policy names, store ID, simulated order rate |
| [`secrets.example.yaml`](Deployment%20Files/secrets.example.yaml) | Template of the Secret `bestbuy-secrets` (real values are never committed) |
| [`bestbuy-all-in-one.yaml`](Deployment%20Files/bestbuy-all-in-one.yaml) | Deployments and Services for the six components |
| [`order-intake-cronjob.yaml`](Deployment%20Files/order-intake-cronjob.yaml) | CronJob that moves new orders from the queue into Cosmos DB every minute |
| [`virtual-customer-seed-job.yaml`](Deployment%20Files/virtual-customer-seed-job.yaml) | Job that places a fixed batch of 500 orders for the analytics known-answer test |
| [`github-deployer-rbac.yaml`](Deployment%20Files/github-deployer-rbac.yaml) | Service account, Role and token used by the pipelines (namespace-scoped, least privilege) |

## 3. Retail workflow

* **Customer:** browses 10 electronics products in 5 categories (laptops, phones, TVs, audio,
  gaming), adds them to the cart (prices and totals in CAD) and checks out.
* **Order service:** rejects invalid orders with HTTP 400 (empty cart, missing customer, non-integer
  or zero quantities, non-positive prices), stamps valid orders with `createdAt` and sends them to
  Service Bus. If the broker doesn't confirm delivery, the customer gets HTTP 503 instead of a false
  success.
* **Message broker: Azure Service Bus.** Queue `orders`, 14-day message TTL, dead-lettering after
  10 failed deliveries. Two queue-level SAS policies give least privilege: `order-sender` can only
  send and `makeline-listener` can only listen. Both services speak AMQP 1.0 over TLS (port 5671).
* **Database: Azure Cosmos DB for NoSQL.** Database `orderdb`, container `orders`, partition key
  `/storeId` (one value per store, so a chain of stores spreads across partitions).
* **Employee:** the portal lists pending orders with the time they were placed; opening one and
  clicking *Complete Order* marks it complete and records `completedAt`.

## 4. Business analytics

**The manager's question:** *Which products and categories bring in the most revenue, and how
concentrated is that revenue?* It tells the manager which products to keep in stock and promote,
and whether the store depends on a few big-ticket items.

**Service: Azure Data Explorer** (database `bestbuy`). A Cosmos DB data connection reads the change
feed of `orderdb/orders` with the cluster's managed identity (no keys), so every order the running
application writes, and every status change, arrives in the `Orders` table within about 30 seconds.
The KQL is in [`analytics/`](analytics):

* [`01-setup.kql`](analytics/01-setup.kql): table, JSON mapping, ingestion batching policy, and two
  functions. `LatestOrders()` keeps the latest version of each order (an order that is completed
  appears twice in the change feed); `OrderLines()` expands each order into lines with revenue.
  `Products` is loaded from the live product-service by [`setup/load_products.py`](setup/load_products.py).
* [`02-business-question.kql`](analytics/02-business-question.kql): revenue by product, revenue by
  category, and the totals used for verification.

### Result

Data from the running application on 12 December 2026: **1,003 orders, 3,013 units, $1,753,369.87 CAD**
(500 + 500 orders from the seed Job at a 10,000-orders/month product mix, the live virtual customer and my
own test orders). Full output: [`analytics/results.md`](analytics/results.md).

**Revenue by category**

| Category | Units | Revenue (CAD) | Share |
| --- | ---: | ---: | ---: |
| Laptops | 443 | $559,445.57 | 31.9% |
| Phones | 758 | $447,342.42 | 25.5% |
| TVs | 447 | $403,645.53 | 23.0% |
| Gaming | 615 | $172,943.85 | 9.9% |
| Audio | 750 | $169,992.50 | 9.7% |

**Top 5 products by revenue**

| Rank | Product | Units | Revenue (CAD) | Share |
| ---: | --- | ---: | ---: | ---: |
| 1 | Aurora 15 Laptop | 332 | $365,196.68 | 20.8% |
| 2 | Nova X 128GB Smartphone | 331 | $297,896.69 | 17.0% |
| 3 | Vista 65" QLED 4K Smart TV | 174 | $226,198.26 | 12.9% |
| 4 | Aurora 14 Ultrabook | 111 | $194,248.89 | 11.1% |
| 5 | Vista 55" 4K UHD Smart TV | 273 | $177,447.27 | 10.1% |

**What it means for the manager:** laptops, phones and TVs bring in 80% of revenue, and the top five
products alone bring in 72%. Accessories sell the most units (Echo Buds is the best seller by units, with
500) but bring in little revenue (Echo Buds 4.3%, the controller 2.1%). Stock and promotion should
prioritise the Aurora 15 and Nova X; accessories are better used as add-ons to those big-ticket orders
than as products to promote on their own.

### How I know the result is correct

I verified the result three independent ways. The output below is copied unedited from
[`setup/verify_analytics.py`](setup/verify_analytics.py).

**1. Known-answer test.** I paused the live virtual customer, saved the Data Explorer totals, and ran the
seed Job. The Job computes its own ground truth while it places the orders (`DONE: 500 of 500 orders
accepted, accepted revenue $882815.01 CAD`). After the queue drained, Data Explorer had grown by exactly
500 orders and exactly that revenue:

```
Before: {'orders': 503, 'units': 1514, 'revenue': 870554.86}
After:  {'orders': 1003, 'units': 3013, 'revenue': 1753369.87}
[PASS] new orders = seed batch: 500 vs 500
[PASS] new revenue = seed ground truth: $882,815.01 vs $882,815.01
```

**2. Reconciliation with the system of record.** Every total, and the revenue of each of the 10 products,
equals the same figure computed directly in Cosmos DB with SQL. The same run also proves that nothing was
lost or double counted: the change feed delivered 1,005 rows (orders I completed in the employee portal
arrive again with the new status), deduplicated to 1,003 orders; every order line uses the catalog price;
and the Service Bus queue is empty.

```
Cosmos DB : 1003 orders, 3013 units, $1,753,369.87
Data Expl.: 1003 orders, 3013 units, $1,753,369.87
[PASS] order count matches: 1003 vs 1003
[PASS] units match: 3013 vs 3013
[PASS] revenue matches to the cent: $1,753,369.87 vs $1,753,369.87
[PASS] revenue matches for every product: 10 products compared
[PASS] each order counted once: 1005 raw change-feed rows -> 1003 orders
[PASS] every line uses the catalog price: 0 lines differ
[PASS] Service Bus queue drained: 0 active messages left
ALL CHECKS PASSED
```

**3. Order-level spot check.** Test order `3360148124328842` (1 × Aurora 15 Laptop at $1,099.99 + 2 × Echo
Buds at $149.99 = $1,399.97) appears in Data Explorer with the same items and, after the employee completed
it, with status 2 (Complete) and its `completedAt` time.

The method is described in [`analytics/03-verification.md`](analytics/03-verification.md) and
automated by [`setup/verify_analytics.py`](setup/verify_analytics.py).

## 5. Deployment and delivery

* **Containers:** every component has a Dockerfile; images are published to Docker Hub as
  `alha0086/bestbuy-<component>`, tagged with the commit SHA and `latest`.
* **AKS:** cluster `bestbuy-aks` (Kubernetes 1.36, Free tier, 2 × Standard_B2as_v2 nodes, North
  Central US). All workloads run in the `bestbuy` namespace with CPU and memory requests and limits,
  and readiness/liveness probes on the HTTP services.
* **ConfigMaps and Secrets:** every endpoint and name comes from `bestbuy-config`; every key comes
  from `bestbuy-secrets` through `secretKeyRef`. No credentials are in any image or manifest.
* **CI/CD (GitHub Actions), one pipeline per component** (`.github/workflows/ci-cd.yaml`):
  1. **test:** real checks for that language: ESLint and a production build for the two Vue apps,
     `node --test` (10 tests) for order-service, `go vet` and `go test` (5 tests) for
     makeline-service, `cargo test` for product-service (3 catalog tests) and virtual-customer (5 tests).
  2. **build-and-push:** Docker Buildx build with layer caching, pushed as `:<sha>` and `:latest`.
  3. **deploy:** `kubectl set image` to the new SHA tag, records the change cause, then waits for
     `kubectl rollout status` and lists the new pods. A failed test or build stops the pipeline
     before anything is deployed.
* **Least-privilege deploy identity:** the pipelines don't use the cluster-admin kubeconfig. Their
  `KUBE_CONFIG_DATA` secret holds a token for the `github-deployer` service account, which can only
  get/patch Deployments and read pods in `bestbuy` (`kubectl auth can-i delete deployments` → no,
  `get secrets` → no).

## 6. Azure service choices and trade-offs

| Need | Service chosen | Why | Trade-off considered |
| --- | --- | --- | --- |
| Run the containers | **Azure Kubernetes Service** (Free tier) | Required by the brief; one cluster runs all seven workloads with rolling updates, self-healing and probes. | **Free vs Standard tier:** Standard adds the 99.95% API-server SLA for about $104/month. For a prototype the Free tier is enough; production should move to Standard. **AKS vs Azure Container Apps:** Container Apps would be cheaper at this size but doesn't meet the brief and gives less control. |
| Hand off orders asynchronously | **Azure Service Bus, Basic tier** | Fully managed AMQP 1.0 broker, so the existing order and makeline code works unchanged; durable queue with dead-lettering; queue-level send/listen keys. | **Basic vs Standard:** Basic costs only per operation (cents at 10,000 orders) but has no topics, sessions or duplicate detection. Standard costs about $14/month base. A queue is all this workflow needs today; moving to Standard would let more services subscribe to new orders (e.g. email confirmations). **Service Bus vs RabbitMQ in the cluster:** RabbitMQ is free but loses messages when its pod restarts (shown in Lab 7). |
| Persist orders and status | **Azure Cosmos DB for NoSQL, serverless** | makeline-service already supports it; JSON documents fit orders with variable items; the change feed drives the analytics with no extra code. | **Serverless vs provisioned throughput:** serverless costs only for RUs used (well under $1 at this workload) but has no SLA for multi-region writes and caps a container at 1 TB. A provisioned 400 RU/s container would cost about $30/month even when idle. **Cosmos DB vs Azure DocumentDB (MongoDB vCore):** DocumentDB has a free tier but no change feed connector to Data Explorer. |
| Analytics on live data | **Azure Data Explorer, Dev (No SLA) SKU** | Native Cosmos DB change-feed ingestion with managed identity, KQL for fast aggregation, a built-in web UI and dashboards the manager can use. | **Dev vs Standard SKU:** Dev has no SLA and one node but no Data Explorer markup; production would use a 2-node Standard cluster (about 2.5× the cost) or Microsoft Fabric Real-Time Intelligence. **Data Explorer vs Synapse Link:** Synapse Link for Cosmos DB is no longer offered for new projects. **Data Explorer vs querying Cosmos DB directly:** cross-partition aggregations would cost RUs on the operational database and slow the store. |
| Container registry | **Docker Hub** (public) | Free for public images and already used in the course labs. | Azure Container Registry Basic (about $7/month) would keep images private and in Azure; not needed for a public prototype. |

**Regions:** AKS, Service Bus and Data Explorer run in **North Central US** and Cosmos DB in
**Belgium Central**. A production Best Buy Canada deployment should run in **Canada Central** for
data residency and latency. The prototype couldn't: the Azure for Students subscription only allows
five regions (Canada Central is blocked by policy), and Cosmos DB had no capacity in North Central
US when I created it (see the troubleshooting log).

## 7. Monthly cost estimate (CAD)

Pay-as-you-go prices **before student credits**, for the deployment as built (regions as deployed), at
**10,000 orders/month**. Unit prices are in CAD from the Azure Retail Prices API on 12 December 2026
([`pricing/prices-CAD.json`](pricing/prices-CAD.json), fetched by [`setup/fetch_prices.py`](setup/fetch_prices.py));
the table is generated by [`setup/cost_estimate.py`](setup/cost_estimate.py). 1 month = 730 hours.

| Service | What is billed | Calculation | CAD / month |
| --- | --- | --- | ---: |
| Azure Kubernetes Service | Control plane, Free tier | No charge on the Free tier (Standard tier would add $104.46) | $0.00 |
| Azure Kubernetes Service | 2 × Standard_B2as_v2 Linux nodes | 2 × 730 h × $0.1076/h | $157.10 |
| Azure Kubernetes Service | 2 × 128 GiB Premium SSD OS disks (P10) | 2 × $28.2149/month | $56.43 |
| Azure Load Balancer (Standard) | 3 rules (2 web apps + outbound), within the first 5 | 730 h × $0.0358/h; data processed negligible | $26.13 |
| Public IP addresses (Standard) | 3 static IPv4 (store-front, store-admin, egress) | 3 × 730 h × $0.0072/h | $15.77 |
| Azure Service Bus | Basic tier, queue `orders` | 73,200 operations × $0.0716/million | $0.01 |
| Azure Cosmos DB for NoSQL | Serverless, request units | 10,000 × 100 RU = 1.0 M RU × $0.4366/M | $0.44 |
| Azure Cosmos DB for NoSQL | Storage (transactional) | ≤ 0.11 GB × $0.3579/GB (1 KB per order, a year kept) | $0.04 |
| Azure Data Explorer | Dev(No SLA) Standard_E2a_v4 engine node | 730 h × $0.1804/h; no Data Explorer markup on Dev | $131.69 |
| Azure Data Explorer | Data-management node (assumed D1 v2) | 730 h × $0.1045/h | $76.28 |
| Azure Data Explorer | Storage | < 1 GB compressed; Standard LRS | $0.05 |
| Bandwidth | Cross-region (North Central US ↔ Belgium Central) and internet egress | ≈0.04 GB × $0.0716/GB; first 100 GB of internet egress free | $0.01 |
| Docker Hub | Public repositories | Free plan | $0.00 |
| GitHub Actions | Public repositories | Free for public repos | $0.00 |
| **Total** | | | **$463.95** |

Subtotals: Azure Kubernetes Service $213.53, Azure Load Balancer $26.13, Public IP addresses $15.77, Azure Service Bus $0.01, Azure Cosmos DB for NoSQL $0.48, Azure Data Explorer $208.03, Bandwidth $0.01

Cost per order: $0.046 CAD

**Assumptions**

* 10,000 orders/month, about 14 an hour, with 1–3 items each; one order document is about 1 KB.
* Service Bus: 3 operations per order (send, receive, complete), plus one empty poll a minute from the
  order-intake CronJob.
* Cosmos DB: 100 request units per order, a generous allowance (insert about 10 RU, status update about
  10 RU, the rest for employee-portal queries and change-feed reads).
* Data Explorer: the Dev SKU has one engine node and one data-management node. Microsoft does not publish
  the data-management node's size; I assumed a D1 v2 VM. The Data Explorer markup is not charged on Dev
  clusters.
* Every component runs 24/7. Nothing is reserved; no savings plan.

**What drives the cost.** 92% of the bill is fixed compute that doesn't depend on order volume: AKS nodes
and disks ($214) and the Data Explorer cluster ($208). The order path itself (Service Bus and Cosmos DB)
costs under $1 at 10,000 orders and grows linearly, about $0.05 per 1,000 orders. Volume could grow
10-fold before the order path costs more than a few dollars.

**Ways to cut it for production:**

* stop the Data Explorer cluster outside business hours (it bills only while running), about −$100
* 1-year reserved instances for the AKS nodes, roughly a third off the node compute
* Standard SSD (E10) instead of Premium SSD OS disks, −$29

A production deployment should also add the AKS Standard tier for the API-server SLA (+$104) and a
2-node Data Explorer Standard cluster or a Fabric Real-Time Intelligence capacity.

## 8. Deployment instructions

Prerequisites: Azure CLI (with the `kusto` extension), kubectl, Python 3 with `certifi`, `pynacl`
and `azure-cosmos`, a Docker Hub account and a GitHub account.

```bash
# 1. Azure resources (names used in this deployment)
az group create -n CST8915-Final -l northcentralus
az aks create -g CST8915-Final -n bestbuy-aks --node-count 2 --node-vm-size Standard_B2as_v2 --tier free --no-ssh-key
az servicebus namespace create -g CST8915-Final -n bestbuy-sb-fg1zt -l northcentralus --sku Basic
az servicebus queue create -g CST8915-Final --namespace-name bestbuy-sb-fg1zt -n orders --max-delivery-count 10 --default-message-time-to-live P14D
az servicebus queue authorization-rule create -g CST8915-Final --namespace-name bestbuy-sb-fg1zt --queue-name orders -n order-sender --rights Send
az servicebus queue authorization-rule create -g CST8915-Final --namespace-name bestbuy-sb-fg1zt --queue-name orders -n makeline-listener --rights Listen
az cosmosdb create -g CST8915-Final -n bestbuy-orders-fg1zt --locations regionName=belgiumcentral --capabilities EnableServerless
az cosmosdb sql database create -g CST8915-Final -a bestbuy-orders-fg1zt -n orderdb
az cosmosdb sql container create -g CST8915-Final -a bestbuy-orders-fg1zt -d orderdb -n orders --partition-key-path /storeId
az kusto cluster create -g CST8915-Final -n bestbuyadxfg1zt -l northcentralus --sku name="Dev(No SLA)_Standard_E2a_v4" tier=Basic capacity=1 --type SystemAssigned
az kusto database create -g CST8915-Final --cluster-name bestbuyadxfg1zt --database-name bestbuy --read-write-database location=northcentralus soft-delete-period=P365D hot-cache-period=P31D

# 2. Kubernetes
az aks get-credentials -g CST8915-Final -n bestbuy-aks
cd "Deployment Files"
kubectl apply -f namespace.yaml -f config-maps.yaml -f github-deployer-rbac.yaml
../setup/create-k8s-secrets.sh CST8915-Final bestbuy-sb-fg1zt bestbuy-orders-fg1zt   # keys go from Azure straight into the Secret
kubectl apply -f bestbuy-all-in-one.yaml -f order-intake-cronjob.yaml
kubectl -n bestbuy get svc store-front store-admin     # EXTERNAL-IP of each web app

# 3. Pipelines: create the repos, then store DOCKERHUB_TOKEN, DOCKERHUB_USERNAME and KUBE_CONFIG_DATA
cd ../setup
python github_setup.py repos
python github_setup.py kube         # namespace-scoped deployer token, not cluster admin
python github_setup.py dockerhub    # asks for the Docker Hub token at a hidden prompt
# push each component repo to main: its pipeline tests, builds, pushes and deploys it

# 4. Analytics
#   give the Data Explorer identity "Cosmos DB Account Reader Role" + the Cosmos DB Built-in Data Reader
#   data-plane role, create the Cosmos DB data connection (table Orders, mapping OrdersMapping), then:
export BB_ADX_URI=https://bestbuyadxfg1zt.northcentralus.kusto.windows.net BB_COSMOS=bestbuy-orders-fg1zt BB_SB=bestbuy-sb-fg1zt
python run_kql_setup.py && python load_products.py
python verify_analytics.py reconcile
```

## 9. Troubleshooting log

**1. Cosmos DB couldn't be created in North Central US.** The first create failed with
`ServiceUnavailable`: the region had no capacity for new Cosmos DB accounts. The student subscription only
allows five regions, so I deleted the failed account and created `bestbuy-orders-fg1zt` in **Belgium
Central**. This puts the database on another continent from the services that use it. It works, but
each order write crosses the Atlantic (about 100 ms) and the change feed crosses it back to Data Explorer.
The cost impact is negligible (well under $0.10/month). In production everything would be in one
Canadian region. A related limit: the Data Explorer Dev SKU isn't offered in Belgium Central, so Data
Explorer had to stay in North Central US.

**2. A Kubernetes path mangled by Git Bash.** Creating the Cosmos DB container with
`--partition-key-path /storeId` from Git Bash produced the partition key `C:/Program Files/Git/storeId`.
MSYS converts arguments that look like Unix paths. Setting `MSYS_NO_PATHCONV=1` fixed it.

**3. product-service pipeline failures.** Run 1 failed in the test job. The starter's WASM rule-engine
tests load `tests/rule_engine.wasm`, a compiled plugin that isn't in the repository (the feature is off in
production). I limited CI to the catalog tests. Run 2 then failed with **no jobs at all**: the filter
`cargo test --lib data::` ended with a colon, which made the YAML invalid, and GitHub refuses to start an
invalid workflow. Changing it to `cargo test --lib -- data::tests` fixed it (run 3 green).

**4. Orders stuck in the queue.** The starter's makeline-service only takes orders off Service Bus when
something calls `GET /order/fetch`, which normally happens when an employee opens the portal. Overnight,
orders would sit in the queue and never reach the database or the analytics. I added the `order-intake`
CronJob, which calls the endpoint every minute.

**5. Order-ID collisions.** The starter generated order IDs with `rand.Intn(100000)`. At 10,000 orders a
month, a collision is practically certain within the first month (birthday problem). Because the status
update is a patch by ID, a collision would complete the wrong customer's order. IDs are now random
16-digit numbers.

**6. The known-answer test was off by one cent.** The first seed batch reported $866,694.93, but Data
Explorer and Cosmos DB both showed $866,694.94. The exact decimal sum of the orders in Cosmos DB was
$866,694.94, so the error was in the generator: it added prices as floating point (`f64`), which drifts
over 500 orders. It now adds money in integer cents. The rerun matched to the cent.

## 10. Starter code reused and what I changed

The six components start from the **Algonquin Pet Store (On Steroids)** repositories used in Labs 8
and 9 (forks of the course's versions of Microsoft's AKS Store Demo). Each repository's commit
history shows the starter commits first, then my changes. What I built or changed:

| Component | Changes |
| --- | --- |
| product-service | Replaced the pet catalog with 10 Best Buy electronics products in CAD with categories; added catalog unit tests. |
| store-front | Best Buy branding (logo, colours, my own SVG product art; no pet images); fixed a cart bug where quantities were joined as strings ("1" + "2" = "12"); prices, line totals and an order total in CAD. |
| store-admin | Rebranded as the employee portal; order list shows when each order was placed, readable statuses (Pending/Complete) and CAD totals; no crash when a product is missing from the catalog. |
| order-service | Input validation with HTTP 400; `createdAt` timestamp; only known item fields are forwarded; removed example routes; first real unit tests (10). |
| makeline-service | Order IDs were `rand.Intn(100000)`, which collides within days at 10,000 orders a month (and an update would then hit the wrong order); now random 16-digit IDs. Records `createdAt`/`completedAt` (Cosmos DB patch sets `completedAt`). First unit tests (5). |
| virtual-customer | Orders real catalog products at catalog prices (the starter sent random prices from $1 to $100 and could never order product 10), popularity weights, `MAX_ORDERS` for a fixed batch with a ground-truth revenue summary, unit tests. |
| All | Replaced the lab pipelines (which only echoed "simulating tests") with real test, build-and-push and deploy jobs; least-privilege deploy identity. |
| New | Service Bus and Cosmos DB configuration through ConfigMap/Secret, order-intake CronJob, seed Job, Data Explorer analytics, verification and setup scripts, cost estimate. |

## 11. Generative AI disclosure

I used generative AI as a development assistant on this project, as permitted by the course's AI
policy.

* **Tool:** Claude (Anthropic), model Claude Opus 5.5, used through Claude Code, December 2026.
* **What it helped with:**
  * drafting and editing code changes in the six services
  * GitHub Actions workflows, Kubernetes manifests, and the KQL and Python setup/verification scripts
  * running Azure CLI and kubectl commands
  * drafting this README
* **What I did:**
  * chose the architecture, services and business question
  * reviewed the changes and ran the tests and pipelines
  * deployed and verified the system on Azure
  * checked the analytics numbers and the cost figures against their sources
  * I am responsible for all content

Citation: Anthropic. (2026). *Claude* (Opus 5.5) [Large language model]. https://www.anthropic.com/claude

## 12. References

1. Microsoft. *Azure Retail Prices REST API*. https://learn.microsoft.com/rest/api/cost-management/retail-prices/azure-retail-prices (prices fetched 12 December 2026, CAD)
2. Microsoft. *Azure Kubernetes Service pricing*. https://azure.microsoft.com/pricing/details/kubernetes-service/
3. Microsoft. *Service Bus pricing*. https://azure.microsoft.com/pricing/details/service-bus/
4. Microsoft. *Azure Cosmos DB pricing (serverless)*. https://azure.microsoft.com/pricing/details/cosmos-db/serverless/
5. Microsoft. *Azure Data Explorer pricing*. https://azure.microsoft.com/pricing/details/data-explorer/
6. Microsoft. *Select a SKU for your Azure Data Explorer cluster*. https://learn.microsoft.com/azure/data-explorer/manage-cluster-choose-sku
7. Microsoft. *Azure Data Explorer pricing calculator*. https://learn.microsoft.com/azure/data-explorer/pricing-calculator
8. Microsoft. *Ingest data from Azure Cosmos DB into Azure Data Explorer*. https://learn.microsoft.com/azure/data-explorer/ingest-data-cosmos-db-connection
9. Microsoft. *Load Balancer pricing*. https://azure.microsoft.com/pricing/details/load-balancer/
10. Microsoft. *IP Addresses pricing*. https://azure.microsoft.com/pricing/details/ip-addresses/
11. Microsoft. *Bandwidth pricing*. https://azure.microsoft.com/pricing/details/bandwidth/
12. Microsoft. *AKS Store Demo* (origin of the starter services). https://github.com/Azure-Samples/aks-store-demo
13. R. Mohamed. *CST8915 Final Project assignment*. https://github.com/ramymohamed10/26F_Final_Project_Assignment
