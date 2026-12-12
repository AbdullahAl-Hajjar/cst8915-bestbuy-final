"""Small helpers shared by the analytics scripts: run KQL on Data Explorer and SQL on Cosmos DB.
Sign-in comes from the Azure CLI (az login); the Cosmos DB key is read from Azure at run time
and never printed or saved."""
import json
import os
import ssl
import subprocess
import urllib.request

import certifi

TLS = ssl.create_default_context(cafile=certifi.where())
RG = os.environ.get("BB_RG", "CST8915-Final")
ADX_URI = os.environ["BB_ADX_URI"]          # e.g. https://<cluster>.northcentralus.kusto.windows.net
ADX_DB = os.environ.get("BB_ADX_DB", "bestbuy")
COSMOS_ACCOUNT = os.environ["BB_COSMOS"]    # Cosmos DB account name
AZ = "az.cmd" if os.name == "nt" else "az"


def az(*args):
    return subprocess.run([AZ, *args], capture_output=True, text=True, check=True).stdout.strip()


_token = None


def _adx(path, csl):
    global _token
    if _token is None:
        _token = az("account", "get-access-token", "--resource", ADX_URI, "--query", "accessToken", "-o", "tsv")
    req = urllib.request.Request(f"{ADX_URI}{path}", method="POST",
                                 data=json.dumps({"db": ADX_DB, "csl": csl}).encode(),
                                 headers={"Authorization": f"Bearer {_token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120, context=TLS) as resp:
        body = json.load(resp)
    # v1 response: Tables[0] is the primary result
    table = body["Tables"][0]
    cols = [c["ColumnName"] for c in table["Columns"]]
    return [dict(zip(cols, row)) for row in table["Rows"]]


def kql(query):
    return _adx("/v1/rest/query", query)


def kql_mgmt(command):
    return _adx("/v1/rest/mgmt", command)


def cosmos_container():
    from azure.cosmos import CosmosClient
    key = az("cosmosdb", "keys", "list", "-g", RG, "-n", COSMOS_ACCOUNT, "--query", "primaryMasterKey", "-o", "tsv")
    client = CosmosClient(f"https://{COSMOS_ACCOUNT}.documents.azure.com:443/", credential=key)
    return client.get_database_client("orderdb").get_container_client("orders")


def cosmos_sql(container, query):
    return list(container.query_items(query, enable_cross_partition_query=True))
