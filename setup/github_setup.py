"""Creates the GitHub repositories and stores the pipeline settings.

Usage:
  python github_setup.py repos        create the public repos (skips existing ones)
  python github_setup.py kube         store KUBE_CONFIG_DATA: a kubeconfig for the namespace-scoped
                                      github-deployer service account (not cluster admin)
  python github_setup.py dockerhub    ask for a Docker Hub access token at a hidden prompt and store
                                      it as DOCKERHUB_TOKEN, plus the DOCKERHUB_USERNAME variable
No secret value is printed or written to disk. The GitHub login comes from Git's saved credentials.
"""
import base64
import getpass
import json
import ssl
import subprocess
import sys
import urllib.error
import urllib.request

import certifi
from nacl import encoding, public

TLS = ssl.create_default_context(cafile=certifi.where())
OWNER = "AbdullahAl-Hajjar"
DOCKERHUB_USER = "alha0086"
SERVICE_REPOS = ["bestbuy-store-front", "bestbuy-store-admin", "bestbuy-order-service",
                 "bestbuy-makeline-service", "bestbuy-product-service", "bestbuy-virtual-customer"]
ALL_REPOS = SERVICE_REPOS + ["cst8915-bestbuy-final"]
DESCRIPTIONS = {
    "cst8915-bestbuy-final": "CST8915 final project: a cloud-native Best Buy store on AKS with Azure Service Bus, Cosmos DB and Data Explorer",
}


def request(method, url, body=None, headers=None):
    req = urllib.request.Request(url, method=method, headers=headers or {},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=30, context=TLS) as resp:
            raw = resp.read()
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as err:
        raw = err.read()
        try:
            return err.code, json.loads(raw)
        except ValueError:
            return err.code, {}


def github_headers():
    cred = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                          capture_output=True, text=True, check=True).stdout
    token = dict(line.split("=", 1) for line in cred.splitlines() if "=" in line)["password"]
    return {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28", "Content-Type": "application/json"}


def put_secret(gh, repo, name, value):
    status, key = request("GET", f"https://api.github.com/repos/{OWNER}/{repo}/actions/secrets/public-key", headers=gh)
    if status != 200:
        print(f"{repo}: could not read the public key (HTTP {status})")
        return False
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    encrypted = base64.b64encode(box.encrypt(value.encode())).decode()
    status, _ = request("PUT", f"https://api.github.com/repos/{OWNER}/{repo}/actions/secrets/{name}",
                        {"encrypted_value": encrypted, "key_id": key["key_id"]}, gh)
    print(f"{repo}: secret {name} saved (HTTP {status})")
    return status in (201, 204)


def put_variable(gh, repo, name, value):
    status, _ = request("PATCH", f"https://api.github.com/repos/{OWNER}/{repo}/actions/variables/{name}",
                        {"name": name, "value": value}, gh)
    if status == 404:
        status, _ = request("POST", f"https://api.github.com/repos/{OWNER}/{repo}/actions/variables",
                            {"name": name, "value": value}, gh)
    print(f"{repo}: variable {name}={value} (HTTP {status})")
    return status in (201, 204)


def create_repos(gh):
    for repo in ALL_REPOS:
        status, _ = request("GET", f"https://api.github.com/repos/{OWNER}/{repo}", headers=gh)
        if status == 200:
            print(f"{repo}: already exists")
            continue
        desc = DESCRIPTIONS.get(repo, f"Best Buy store prototype: {repo.removeprefix('bestbuy-')} (CST8915 final project)")
        status, body = request("POST", "https://api.github.com/user/repos",
                               {"name": repo, "description": desc, "private": False, "auto_init": False}, gh)
        print(f"{repo}: created (HTTP {status}) {body.get('message', '')}")


def kubeconfig_for_deployer():
    def kubectl(*args):
        return subprocess.run(["kubectl", *args], capture_output=True, text=True, check=True).stdout
    context = kubectl("config", "current-context").strip()
    if context != "bestbuy-aks":
        sys.exit(f"kubectl points at {context!r}, not bestbuy-aks. Nothing was changed.")
    server = kubectl("config", "view", "--minify", "--raw", "-o", "jsonpath={.clusters[0].cluster.server}")
    ca = kubectl("config", "view", "--minify", "--raw", "-o", "jsonpath={.clusters[0].cluster.certificate-authority-data}")
    token = base64.b64decode(kubectl("-n", "bestbuy", "get", "secret", "github-deployer-token",
                                     "-o", "jsonpath={.data.token}")).decode()
    config = {
        "apiVersion": "v1", "kind": "Config",
        "clusters": [{"name": "bestbuy-aks", "cluster": {"server": server, "certificate-authority-data": ca}}],
        "users": [{"name": "github-deployer", "user": {"token": token}}],
        "contexts": [{"name": "github-deployer@bestbuy-aks",
                      "context": {"cluster": "bestbuy-aks", "user": "github-deployer", "namespace": "bestbuy"}}],
        "current-context": "github-deployer@bestbuy-aks",
    }
    return base64.b64encode(json.dumps(config).encode()).decode()


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in ("repos", "kube", "dockerhub"):
        sys.exit(__doc__)
    gh = github_headers()
    if sys.argv[1] == "repos":
        create_repos(gh)
    elif sys.argv[1] == "kube":
        data = kubeconfig_for_deployer()
        ok = all(put_secret(gh, repo, "KUBE_CONFIG_DATA", data) for repo in SERVICE_REPOS)
        print("All saved." if ok else "Some saves FAILED, see above.")
    else:
        print("Paste ONLY the Docker Hub token (it starts with dckr_pat_). Nothing appears while you paste; then press Enter.")
        token = getpass.getpass(f"Docker Hub access token for {DOCKERHUB_USER} (input hidden): ").strip()
        if not token.startswith("dckr_pat_") or " " in token:
            sys.exit("That isn't a Docker Hub token. Nothing was changed.")
        status, _ = request("POST", "https://hub.docker.com/v2/auth/token",
                            {"identifier": DOCKERHUB_USER, "secret": token}, {"Content-Type": "application/json"})
        if status not in (200, 201):
            status, _ = request("POST", "https://hub.docker.com/v2/users/login",
                                {"username": DOCKERHUB_USER, "password": token}, {"Content-Type": "application/json"})
        if status not in (200, 201):
            sys.exit(f"Docker Hub did not accept that token (HTTP {status}). Nothing was changed.")
        print("Docker Hub accepted the token.")
        ok = True
        for repo in SERVICE_REPOS:
            ok &= put_secret(gh, repo, "DOCKERHUB_TOKEN", token)
            ok &= put_variable(gh, repo, "DOCKERHUB_USERNAME", DOCKERHUB_USER)
        print("All done. Tell Claude the Docker Hub token is set." if ok else "Some saves FAILED, see above.")


if __name__ == "__main__":
    main()
