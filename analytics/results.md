// Q1. Revenue, units and share of revenue by product
| Rank | Category | Product | Orders | Units | Revenue | SharePercent |
|---|---|---|---|---|---|---|
| 1 | Laptops | Aurora 15 Laptop (16GB RAM, 512GB SSD) | 213 | 332 | 365196.68 | 20.8 |
| 2 | Phones | Nova X 128GB Smartphone (Unlocked) | 222 | 331 | 297896.69 | 17.0 |
| 3 | TVs | Vista 65" QLED 4K Smart TV | 114 | 174 | 226198.26 | 12.9 |
| 4 | Laptops | Aurora 14 Ultrabook (32GB RAM, 1TB SSD) | 71 | 111 | 194248.89 | 11.1 |
| 5 | TVs | Vista 55" 4K UHD Smart TV | 183 | 273 | 177447.27 | 10.1 |
| 6 | Phones | Nova Lite 64GB Smartphone (Unlocked) | 289 | 427 | 149445.73 | 8.5 |
| 7 | Gaming | Pulse 5 Gaming Console (1TB) | 139 | 210 | 136497.9 | 7.8 |
| 8 | Audio | Echo Pro Noise-Cancelling Headphones | 170 | 250 | 94997.5 | 5.4 |
| 9 | Audio | Echo Buds True Wireless Earbuds | 342 | 500 | 74995.0 | 4.3 |
| 10 | Gaming | Pulse Wireless Controller | 275 | 405 | 36445.95 | 2.1 |

// Q2. Revenue by category
| Category | Units | Revenue | SharePercent |
|---|---|---|---|
| Laptops | 443 | 559445.57 | 31.9 |
| Phones | 758 | 447342.42 | 25.5 |
| TVs | 447 | 403645.53 | 23.0 |
| Gaming | 615 | 172943.85 | 9.9 |
| Audio | 750 | 169992.5 | 9.7 |

// Q3. Totals used to check the result against Cosmos DB (see 03-verification.kql)
| Orders | FirstOrder | LastOrder | Revenue | Units |
|---|---|---|---|---|
| 1003 | 2026-12-12T18:19:57.192Z | 2026-12-12T18:43:28.607Z | 1753369.87 | 3013 |

// Q4. Fulfilment: how many orders are still waiting for an employee, and how fast completed ones were handled
| State | Orders | AvgMinutesToComplete |
|---|---|---|
| Pending | 1002 | NaN |
| Complete | 1 | 17.6 |
