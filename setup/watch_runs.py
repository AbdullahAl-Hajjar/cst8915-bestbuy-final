"""Waits for the latest CI/CD run of each service repo and prints each job's result.
Usage: python watch_runs.py [repo ...]   (default: all six service repos)"""
import sys
import time

import github_setup as g

repos = sys.argv[1:] or g.SERVICE_REPOS
gh = g.github_headers()
pending = set(repos)
deadline = time.time() + 40 * 60
while pending and time.time() < deadline:
    for repo in sorted(pending):
        status, runs = g.request("GET", f"https://api.github.com/repos/{g.OWNER}/{repo}/actions/runs?per_page=1", headers=gh)
        if status != 200 or not runs.get("workflow_runs"):
            continue
        run = runs["workflow_runs"][0]
        if run["status"] != "completed":
            continue
        _, jobs = g.request("GET", run["jobs_url"], headers=gh)
        summary = ", ".join(f"{j['name']}={j['conclusion']}" for j in jobs.get("jobs", []))
        print(f"{repo}: run #{run['run_number']} {run['conclusion']} ({summary}) {run['html_url']}", flush=True)
        pending.discard(repo)
    if pending:
        time.sleep(20)
for repo in sorted(pending):
    print(f"{repo}: still running after 40 minutes")
