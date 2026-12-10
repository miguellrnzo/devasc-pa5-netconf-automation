#!/usr/bin/env python3
"""
Updates the titles and descriptions of GitHub issues whose text changed in
.github/issues.json (run from the repo folder, logged in with gh).

Only OPEN issues whose title or description differs are changed. Closed issues
are left alone. Note: rewriting a description resets its tick boxes, so run
this before people start ticking steps.
"""
import json
import re
import subprocess

REPO = "miguellrnzo/devasc-pa5-netconf-automation"


def gh(*args):
    r = subprocess.run(["gh", *args], text=True, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.strip())
    return r.stdout


issues = json.load(open(".github/issues.json"))
current = json.loads(gh("issue", "list", "--repo", REPO, "--state", "all", "--limit", "200",
                        "--json", "number,title,body,state"))
by_task = {}
for i in current:
    m = re.match(r"(T\d\d) ", i["title"])
    if m:
        by_task[m.group(1)] = i

changed = 0
for issue in issues:
    cur = by_task.get(issue["id"])
    if not cur:
        print(f"{issue['id']}: not found on GitHub, skipped")
        continue
    body = re.sub(r"#\d+ \((T\d\d)\)",
                  lambda m: f"#{by_task[m.group(1)]['number']} ({m.group(1)})" if m.group(1) in by_task else m.group(0),
                  issue["body"])
    if cur["state"] != "OPEN":
        continue
    if cur["title"].strip() == issue["title"].strip() and cur["body"].strip() == body.strip():
        continue
    gh("issue", "edit", str(cur["number"]), "--repo", REPO, "--title", issue["title"], "--body", body)
    print(f"Updated #{cur['number']} {issue['title']}")
    changed += 1

print(f"\nDone: {changed} issue(s) updated.")
