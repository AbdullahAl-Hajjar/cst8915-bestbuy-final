"""Looks up pay-as-you-go prices in CAD from the public Azure Retail Prices API
(https://prices.azure.com/api/retail/prices, no sign-in) and saves them to analytics/../pricing/prices-CAD.json."""
import json
import pathlib
import ssl
import urllib.parse
import urllib.request

import certifi

TLS = ssl.create_default_context(cafile=certifi.where())
API = "https://prices.azure.com/api/retail/prices"

QUERIES = {
    "aks_node_B2as_v2_linux": "serviceName eq 'Virtual Machines' and armRegionName eq 'northcentralus' and armSkuName eq 'Standard_B2as_v2' and priceType eq 'Consumption'",
    "aks_standard_tier": "serviceName eq 'Azure Kubernetes Service' and armRegionName eq 'northcentralus' and priceType eq 'Consumption'",
    "managed_disk_P10_E10": "serviceName eq 'Storage' and armRegionName eq 'northcentralus' and (skuName eq 'P10 LRS' or skuName eq 'E10 LRS' or skuName eq 'S10 LRS') and priceType eq 'Consumption'",
    "load_balancer": "serviceName eq 'Load Balancer' and armRegionName eq 'northcentralus' and priceType eq 'Consumption'",
    "public_ip": "serviceName eq 'Virtual Network' and armRegionName eq 'northcentralus' and productName eq 'IP Addresses' and priceType eq 'Consumption'",
    "service_bus": "serviceName eq 'Service Bus' and armRegionName eq 'northcentralus' and priceType eq 'Consumption'",
    "cosmos_db_belgiumcentral": "serviceName eq 'Azure Cosmos DB' and armRegionName eq 'belgiumcentral' and priceType eq 'Consumption'",
    "data_explorer": "serviceName eq 'Azure Data Explorer' and armRegionName eq 'northcentralus' and priceType eq 'Consumption'",
    "adx_vm_E2a_v4": "serviceName eq 'Virtual Machines' and armRegionName eq 'northcentralus' and armSkuName eq 'Standard_E2a_v4' and priceType eq 'Consumption'",
    "bandwidth": "serviceName eq 'Bandwidth' and priceType eq 'Consumption' and armRegionName eq 'northcentralus'",
}


def fetch(flt):
    url = f"{API}?currencyCode='CAD'&$filter={urllib.parse.quote(flt)}"
    items = []
    while url:
        with urllib.request.urlopen(url, timeout=60, context=TLS) as resp:
            page = json.load(resp)
        items += page["Items"]
        url = page.get("NextPageLink")
    return [{k: i.get(k) for k in ("productName", "skuName", "meterName", "unitOfMeasure", "retailPrice",
                                   "unitPrice", "tierMinimumUnits", "type", "effectiveStartDate", "currencyCode")}
            for i in items]


out = {name: fetch(flt) for name, flt in QUERIES.items()}
path = pathlib.Path(__file__).resolve().parent.parent / "pricing" / "prices-CAD.json"
path.parent.mkdir(exist_ok=True)
path.write_text(json.dumps(out, indent=1), encoding="utf-8")
for name, rows in out.items():
    print(name, len(rows))
