"""Copies the live catalog from product-service into the Data Explorer Products table.
The category is the text before the first ':' in each product description."""
import json
import subprocess

import bbtools

raw = subprocess.run(["kubectl", "-n", "bestbuy", "exec", "deploy/product-service", "--",
                      "wget", "-qO-", "http://localhost:3002/"], capture_output=True, text=True, check=True).stdout
products = json.loads(raw)


def kql_string(s):
    return json.dumps(s)  # a JSON string literal is a valid KQL string literal


rows = ",\n".join(
    f"{p['id']}, {kql_string(p['name'])}, {kql_string(p['description'].split(':', 1)[0].strip())}, real({p['price']})"
    for p in products)
command = (".set-or-replace Products <|\n"
           "datatable(id: int, name: string, category: string, price: real) [\n" + rows + "\n]")
bbtools.kql_mgmt(command)
for row in bbtools.kql("Products | order by id asc"):
    print(row["id"], row["category"], row["name"], row["price"])
