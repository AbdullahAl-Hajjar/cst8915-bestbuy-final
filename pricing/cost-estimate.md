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
