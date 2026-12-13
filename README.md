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
