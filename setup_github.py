#!/usr/bin/env python3
"""
One-time GitHub setup for the DEVASC Project Activity 5 repo (task T02).

Run it from inside this folder, after installing the GitHub CLI and logging in:
    gh auth login
    gh auth refresh -s project          # lets the script create the project board
    python3 setup_github.py

It will:
  1. create the GitHub repo and push these files (skipped if it already exists)
  2. create the labels and the 4 milestones
  3. create the 27 issues (T01 to T27) from .github/issues.json
  4. invite teammates and assign issues (fill TEAM below first)
  5. create a GitHub Project board and add every issue to it
  6. protect the main branch (pull request + 1 approval)

Safe to run again: existing labels, milestones and issues are skipped.
"""

import json
import os
import re
import subprocess
import sys

REPO_NAME = "devasc-pa5-netconf-automation"
DESCRIPTION = ("DEVASC Project Activity 5: NETCONF/YANG automation for L1 Support "
               "Engineers with Webex notification")
VISIBILITY = "--public"          # change to "--private" if your instructor allows
PROJECT_TITLE = "DEVASC PA5 - NETCONF Automation"

# GitHub usernames. Fill in your teammates before running so they get invited
# and assigned. Leave "" to skip; you can re-run the script later to assign.
TEAM = {
    "Milo": "miguellrnzo",
    "Carlos": "jaaa23",
    "Angelo": "angeloysibido",
    "Tine": "10sison",
}

LABELS = {
    "type: setup": "c5def5", "type: network": "0e8a16", "type: code": "1d76db",
    "type: security": "b60205", "type: testing": "fbca04", "type: docs": "5319e7",
    "type: presentation": "f9d0c4", "type: bug": "d73a4a",
    "owner: milo": "bfdadc", "owner: carlos": "bfdadc", "owner: angelo": "bfdadc",
    "owner: tine": "bfdadc", "priority: high": "e99695",
}
MILESTONES = {
    "M1 Setup and design": "T01 to T09: kickoff, lab, NETCONF, repo, Webex, YANG research, secrets.",
    "M2 Build and test": "T10 to T16: NETCONF workflow, Webex notification, integration, tests, fixes, rollback.",
    "M3 Evidence and documentation": "T17 to T22: reset router, final run and screenshots, rubric answers.",
    "M4 Presentation and submission": "T23 to T27: slides, recording, upload, final check and submit.",
}


def gh(*args, check=True, capture=True):
    r = subprocess.run(["gh", *args], text=True, capture_output=capture)
    if check and r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])} ... failed:\n{r.stderr.strip()}")
    return r


def step(text):
    print(f"\n=== {text}")


def main():
    if subprocess.run(["gh", "--version"], capture_output=True).returncode != 0:
        sys.exit("GitHub CLI (gh) not found. Install it from https://cli.github.com and run 'gh auth login'.")
    login = gh("api", "user", "--jq", ".login").stdout.strip()
    repo = f"{login}/{REPO_NAME}"
    print(f"Logged in as {login}; target repo {repo}")

    step("1. Repository")
    if gh("repo", "view", repo, check=False).returncode == 0:
        print("Repo already exists, skipping creation.")
    else:
        if not os.path.isdir(".git"):
            subprocess.run(["git", "init", "-b", "main"], check=True)
            subprocess.run(["git", "add", "."], check=True)
            subprocess.run(["git", "commit", "-m", "Initial project foundation (T02)"], check=True)
        gh("repo", "create", repo, VISIBILITY, "--description", DESCRIPTION,
           "--source", ".", "--remote", "origin", "--push", capture=False)
        print(f"Created https://github.com/{repo}")

    step("2. Labels and milestones")
    for name, color in LABELS.items():
        gh("label", "create", name, "--color", color, "--force", "--repo", repo)
    existing = {m["title"]: m["number"] for m in json.loads(
        gh("api", f"repos/{repo}/milestones?state=all&per_page=100").stdout)}
    for title, desc in MILESTONES.items():
        if title not in existing:
            gh("api", f"repos/{repo}/milestones", "-f", f"title={title}", "-f", f"description={desc}")
    print("Labels and milestones ready.")

    step("3. Invite teammates")
    for member, user in TEAM.items():
        if user and user.lower() != login.lower():
            r = gh("api", "-X", "PUT", f"repos/{repo}/collaborators/{user}", "-f", "permission=push", check=False)
            print(f"  {member} ({user}): {'invited' if r.returncode == 0 else 'invite failed: ' + r.stderr.strip()}")
    if not any(u for m, u in TEAM.items() if m != "Milo"):
        print("  No teammate usernames filled in TEAM; skipped. Fill them and run again.")

    step("4. Issues")
    issues = json.load(open(os.path.join(".github", "issues.json")))
    current = json.loads(gh("issue", "list", "--repo", repo, "--state", "all", "--limit", "200",
                            "--json", "number,title").stdout)
    by_task = {}
    for i in current:
        m = re.match(r"(T\d\d) ", i["title"])
        if m:
            by_task[m.group(1)] = i["number"]
    for issue in issues:
        if issue["id"] in by_task:
            continue
        url = gh("issue", "create", "--repo", repo, "--title", issue["title"], "--body", issue["body"],
                 "--milestone", issue["milestone"], *sum([["--label", l] for l in issue["labels"]], [])
                 ).stdout.strip()
        by_task[issue["id"]] = int(url.rstrip("/").split("/")[-1])
        print(f"  #{by_task[issue['id']]} {issue['title']}")
    # Fix "Depends on" links if issue numbers are not 1..27 (e.g. repo had issues already)
    for issue in issues:
        body = re.sub(r"#\d+ \((T\d\d)\)", lambda m: f"#{by_task[m.group(1)]} ({m.group(1)})", issue["body"])
        if body != issue["body"]:
            gh("issue", "edit", str(by_task[issue["id"]]), "--repo", repo, "--body", body)
    print(f"{len(by_task)} task issues in the repo.")

    step("5. Assign issues")
    for issue in issues:
        users = [TEAM[o] for o in issue["owners"] if TEAM.get(o)]
        if users:
            r = gh("issue", "edit", str(by_task[issue["id"]]), "--repo", repo,
                   *sum([["--add-assignee", u] for u in users], []), check=False)
            if r.returncode != 0:
                print(f"  {issue['id']}: could not assign {users} (they must accept the invite first)")
    print("Assignment done for every filled-in username.")

    step("6. Project board")
    try:
        projects = json.loads(gh("project", "list", "--owner", login, "--format", "json").stdout)["projects"]
        proj = next((p for p in projects if p["title"] == PROJECT_TITLE), None)
        if not proj:
            proj = json.loads(gh("project", "create", "--owner", login, "--title", PROJECT_TITLE,
                                 "--format", "json").stdout)
        num = str(proj["number"])
        gh("project", "link", num, "--owner", login, "--repo", repo, check=False)
        for tid in sorted(by_task):
            gh("project", "item-add", num, "--owner", login,
               "--url", f"https://github.com/{repo}/issues/{by_task[tid]}", check=False)
        print(f"Project board ready: {proj.get('url', 'see the Projects tab')}")
        print("  In the board, add a 'Board' view grouped by Status. Rename the Status options to:")
        print("  Backlog, To do, In progress, In review, Done (board settings > Status field).")
    except RuntimeError as e:
        print(f"Project board skipped: {e}\nRun 'gh auth refresh -s project' and run this script again.")

    step("7. Protect main branch")
    rules = {"required_status_checks": None, "enforce_admins": False,
             "required_pull_request_reviews": {"required_approving_review_count": 1},
             "restrictions": None}
    r = subprocess.run(["gh", "api", "-X", "PUT", f"repos/{repo}/branches/main/protection", "--input", "-"],
                       input=json.dumps(rules), text=True, capture_output=True)
    print("main is protected (PR + 1 approval)." if r.returncode == 0 else
          f"Branch protection not applied ({r.stderr.strip()[:120]}). Private repos on free accounts "
          "do not support it; the team can follow the PR rule by agreement.")

    print(f"\nDone. Send your team: https://github.com/{repo}")


if __name__ == "__main__":
    main()
