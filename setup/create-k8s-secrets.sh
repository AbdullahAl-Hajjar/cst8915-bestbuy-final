#!/usr/bin/env bash
# Creates the bestbuy-secrets Secret straight from Azure, so the keys are never written to disk,
# printed or committed. Usage: ./create-k8s-secrets.sh <resource-group> <servicebus-namespace> <cosmos-account>
set -euo pipefail
RG="$1"; NS="$2"; COSMOS="$3"

sender_key() { az servicebus queue authorization-rule keys list -g "$RG" --namespace-name "$NS" --queue-name orders -n order-sender --query primaryKey -o tsv; }
listener_key() { az servicebus queue authorization-rule keys list -g "$RG" --namespace-name "$NS" --queue-name orders -n makeline-listener --query primaryKey -o tsv; }
cosmos_key() { az cosmosdb keys list -g "$RG" -n "$COSMOS" --query primaryMasterKey -o tsv; }

kubectl create secret generic bestbuy-secrets -n bestbuy \
  --from-literal=SERVICEBUS_SENDER_KEY="$(sender_key)" \
  --from-literal=SERVICEBUS_LISTENER_KEY="$(listener_key)" \
  --from-literal=COSMOS_KEY="$(cosmos_key)" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "bestbuy-secrets created (values not shown)."
