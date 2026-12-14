# DEVASC Project Activity 5: NETCONF Automation for L1 Support Engineers

A Python console app that lets Level 1 Support Engineers (L1 SEs) make common router changes without management access. It uses NETCONF and YANG models to change a Cisco IOS XE router (CSR1kv), verifies the changes, and posts a notification to the L1/L2 SE Webex Teams space.

**Team plan (tasks, steps, rubric drafts):** [Google Doc](https://docs.google.com/document/d/11-Wty8VxwFm6GOLr36NZeMjzJ98lGpHHtBSKDjYQPfE/edit)
**Project board:** see the Projects tab of this repository.

## What the app does

1. Retrieves and saves the current running-config over NETCONF.
2. Makes three changes using YANG models:
   - Interface description on GigabitEthernet1 (`ietf-interfaces`)
   - New interface Loopback100 with 10.100.100.1/24 (`ietf-interfaces` + `ietf-ip`)
   - Device hostname (`Cisco-IOS-XE-native`)
3. Reads each change back from the router to verify it.
4. Retrieves and saves the new running-config, plus a before/after diff.
5. Sends a summary message to the Webex Teams space.

## Requirements

- DEVASC VM (or any machine with Python 3.8+) that can reach the router
- Cisco CSR1kv / IOS XE router with NETCONF enabled
- A Webex account and a personal access token from https://developer.webex.com

## Setup

Enable NETCONF on the router:

```
configure terminal
 netconf-yang
end
show platform software yang-management process
```

Install the Python packages:

```
pip3 install -r requirements.txt
```

Set your settings as environment variables (copy `.env.example` to `.env` for reference; never commit `.env`):

```
export ROUTER_HOST=192.168.56.101
export ROUTER_PORT=830
export ROUTER_USER=cisco
export ROUTER_PASS='<router password>'
export WEBEX_TOKEN='<your token>'
export WEBEX_ROOM_ID='<room id>'
```

Find the Webex room ID of the team space:

```
python3 l1_netconf_automation.py --rooms
```

## Run

```
python3 l1_netconf_automation.py
```

The script asks for the interface, the new description, the hostname and the engineer's name, then runs all five steps. Output files are saved in `output/` (`running_before_*.xml`, `running_after_*.xml`, `running_diff_*.txt`).

To return the router to its original state, use the commands in `rollback.txt`.

## Sample output

A real run on our demo router (CSR1kv, 192.168.56.104), shortened:

```
STEP 2: Applying three configuration changes
  [OK] Change 1: description on GigabitEthernet1
  [OK] Change 2: create Loopback100 10.100.100.1/255.255.255.0
  [OK] Change 3: hostname CSR1kv-DEVASC

STEP 3: Verifying the changes
  [VERIFIED] Change 1 - interface description
  [VERIFIED] Change 2 - loopback interface
  [VERIFIED] Change 3 - hostname

Differences (before -> after)
-      <hostname>CSR1kv</hostname>
+      <hostname>CSR1kv-DEVASC</hostname>
+          <description>Customer link - updated by L1 SE automation</description>
+          <name>100</name>
+          <description>Management loopback - created by NETCONF</description>
+                <address>10.100.100.1</address>

STEP 5: Notifying L1/L2 SEs on Webex Teams
  Message sent to Webex (message id: ...)
Finished: SUCCESS
```

## Troubleshooting

| Error | Cause | Fix |
|---|---|---|
| `Could not open socket to <ip>:830` | Router VM is off, NETCONF not ready yet, or wrong IP | Start the CSR1kv VM, wait a few minutes, check the IP with `show ip interface brief`, test with `Test-NetConnection <ip> -Port 830` |
| `Incompatible ssh peer (no acceptable host key)` | paramiko 5 no longer accepts the router's ssh-rsa host key | `pip install -r requirements.txt` (pins `paramiko<4`) |
| `AuthenticationError` | Wrong `ROUTER_USER` / `ROUTER_PASS` | Set the right credentials |
| `ROUTER_PASS is not set` | Password environment variable missing | Set `ROUTER_PASS` before running |
| Webex `401` | Token expired (tokens last 12 hours) | Copy a fresh token from developer.webex.com |
| `[NOT VERIFIED] ... rpc-error` | The router rejected a read or write | Check the XML against the pyang trees in `yang/` |

Your router's IP may differ from the default 192.168.56.101: check it with `show ip interface brief` and set `ROUTER_HOST`.

## Security

- Router credentials and the Webex token are read from environment variables, never stored in the code or in Git.
- `.env` and `output/` are in `.gitignore`.
- NETCONF runs over SSH (port 830), so the session is encrypted.
- L1 SEs use the app; they never receive the router credentials directly.
- The Webex personal access token expires 12 hours after it is copied.

## How we work

- Every task is a GitHub issue (T01 to T27), assigned to one owner, grouped into 4 milestones.
- Work happens on branches (`feature/<name>`, `fix/<issue>`), merged into `main` through a pull request with one review.
- Problems and fixes are logged in the "Evidence & Problem Log" tab of the team doc.

## Team

| Member | Role |
|---|---|
| Milo | Project Lead and Network Engineer |
| Carlos | Developer (YANG and NETCONF) |
| Angelo | Developer (Webex integration and DevOps) |
| Tine | Security, QA and Presentation |
