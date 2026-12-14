#!/usr/bin/env python3
"""
DEVASC Project Activity 5 - Network Programmability and Automation
L1 Support Engineer NETCONF automation tool

What it does (the Operational Objective, in order):
  1. Verifies (retrieves and saves) the current running-config over NETCONF
  2. Makes three configuration changes using YANG data models:
       Change 1 - Interface description         (ietf-interfaces)
       Change 2 - New Loopback interface + IP    (ietf-interfaces + ietf-ip)
       Change 3 - Device hostname                (Cisco-IOS-XE-native)
  3. Verifies each change by reading it back from the device
  4. Retrieves and saves the new running-config (plus a before/after diff)
  5. Sends a notification to the Webex Teams space for L1 and L2 SEs

Requirements:
  pip install ncclient requests

Settings come from environment variables so no passwords or tokens
are written in the code (keep them out of Git):
  ROUTER_HOST, ROUTER_PORT, ROUTER_USER, ROUTER_PASS
  WEBEX_TOKEN, WEBEX_ROOM_ID
"""

import difflib
import os
import sys
import xml.dom.minidom
from datetime import datetime

import requests
from ncclient import manager
from ncclient.operations import RPCError

# ---------------------------------------------------------------------------
# Settings (defaults match the DEVASC CSR1kv lab VM; change if yours differ)
# ---------------------------------------------------------------------------
ROUTER = {
    "host": os.getenv("ROUTER_HOST", "192.168.56.101"),
    "port": int(os.getenv("ROUTER_PORT", "830")),
    "username": os.getenv("ROUTER_USER", "cisco"),
    "password": os.getenv("ROUTER_PASS", ""),
    "hostkey_verify": False,
    "device_params": {"name": "iosxe"},  # use "csr" on older ncclient versions
    "timeout": 60,
}

WEBEX_TOKEN = os.getenv("WEBEX_TOKEN", "")
WEBEX_ROOM_ID = os.getenv("WEBEX_ROOM_ID", "")
WEBEX_URL = "https://webexapis.com/v1"

# Defaults for the three changes (the L1 SE can override them at the prompt)
DEFAULT_INTERFACE = "GigabitEthernet1"
DEFAULT_DESCRIPTION = "Customer link - updated by L1 SE automation"
LOOPBACK_NAME = "Loopback100"
LOOPBACK_IP = "10.100.100.1"
LOOPBACK_MASK = "255.255.255.0"
DEFAULT_HOSTNAME = "CSR1kv-DEVASC"

OUTPUT_DIR = "output"

# ---------------------------------------------------------------------------
# NETCONF filters and payloads (built from the YANG models)
# ---------------------------------------------------------------------------
NS_IF = "urn:ietf:params:xml:ns:yang:ietf-interfaces"
NS_IP = "urn:ietf:params:xml:ns:yang:ietf-ip"
NS_NATIVE = "http://cisco.com/ns/yang/Cisco-IOS-XE-native"
NS_IANA = "urn:ietf:params:xml:ns:yang:iana-if-type"


def payload_interface_description(interface, description):
    """Change 1: ietf-interfaces -> interfaces/interface/description"""
    return f"""
<config>
  <interfaces xmlns="{NS_IF}">
    <interface>
      <name>{interface}</name>
      <description>{description}</description>
    </interface>
  </interfaces>
</config>"""


def payload_loopback(name, ip, mask):
    """Change 2: ietf-interfaces + ietf-ip -> new loopback with IPv4 address"""
    return f"""
<config>
  <interfaces xmlns="{NS_IF}">
    <interface>
      <name>{name}</name>
      <description>Management loopback - created by NETCONF</description>
      <type xmlns:ianaift="{NS_IANA}">ianaift:softwareLoopback</type>
      <enabled>true</enabled>
      <ipv4 xmlns="{NS_IP}">
        <address>
          <ip>{ip}</ip>
          <netmask>{mask}</netmask>
        </address>
      </ipv4>
    </interface>
  </interfaces>
</config>"""


def payload_hostname(hostname):
    """Change 3: Cisco-IOS-XE-native -> native/hostname"""
    return f"""
<config>
  <native xmlns="{NS_NATIVE}">
    <hostname>{hostname}</hostname>
  </native>
</config>"""


def filter_description(name):
    """Read back only the interface description (fix for issue #32: reading the
    whole interface fails on routers whose interface also has an IPv6 address)."""
    return f"""
<filter>
  <interfaces xmlns="{NS_IF}">
    <interface><name>{name}</name><description/></interface>
  </interfaces>
</filter>"""


def filter_interface(name):
    return f"""
<filter>
  <interfaces xmlns="{NS_IF}">
    <interface><name>{name}</name></interface>
  </interfaces>
</filter>"""


FILTER_HOSTNAME = f"""
<filter>
  <native xmlns="{NS_NATIVE}"><hostname/></native>
</filter>"""

# Whole IOS XE native tree = the device's running-config in YANG form
FILTER_NATIVE = f"""
<filter>
  <native xmlns="{NS_NATIVE}"/>
</filter>"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def banner(text):
    print("\n" + "=" * 70)
    print(f" {text}")
    print("=" * 70)


def pretty(xml_text):
    return xml.dom.minidom.parseString(xml_text).toprettyxml(indent="  ")


def ask(prompt, default):
    value = input(f"{prompt} [{default}]: ").strip()
    return value or default


def get_running(m, xml_filter=FILTER_NATIVE):
    reply = m.get_config(source="running", filter=xml_filter)
    return pretty(reply.xml)


def save(filename, content):
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, filename)
    with open(path, "w") as f:
        f.write(content)
    return path


def edit(m, payload, label):
    try:
        reply = m.edit_config(target="running", config=payload)
    except RPCError as err:
        print(f"  [FAILED] {label}")
        print(f"    rpc-error: {err.tag or ''} {err.message or err}".rstrip())
        print("    Check the namespace and element names against the pyang tree.")
        return False
    status = "OK" if reply.ok else "FAILED"
    print(f"  [{status}] {label}")
    if not reply.ok:
        print(reply)
    return reply.ok


def verify(m, xml_filter, expected_values, label):
    """Read the change back from the device and confirm the values are there."""
    try:
        data = get_running(m, xml_filter)
    except RPCError as err:
        print(f"  [NOT VERIFIED] {label} - rpc-error: {err.message or err}")
        return False
    missing = [v for v in expected_values if v not in data]
    if missing:
        print(f"  [NOT VERIFIED] {label} - missing: {missing}")
        return False
    print(f"  [VERIFIED] {label}")
    print(data)
    return True


def send_webex(markdown_text):
    if not WEBEX_TOKEN or not WEBEX_ROOM_ID:
        print("  WEBEX_TOKEN or WEBEX_ROOM_ID not set - message not sent.")
        return False
    headers = {
        "Authorization": f"Bearer {WEBEX_TOKEN}",
        "Content-Type": "application/json",
    }
    body = {"roomId": WEBEX_ROOM_ID, "markdown": markdown_text}
    r = requests.post(f"{WEBEX_URL}/messages", headers=headers, json=body, timeout=30)
    if r.status_code == 200:
        print(f"  Message sent to Webex (message id: {r.json().get('id')})")
        return True
    print(f"  Webex error {r.status_code}: {r.text}")
    return False


def list_webex_rooms():
    """Run with --rooms to find the roomId of your team's Webex space."""
    headers = {"Authorization": f"Bearer {WEBEX_TOKEN}"}
    r = requests.get(f"{WEBEX_URL}/rooms", headers=headers, timeout=30)
    r.raise_for_status()
    for room in r.json().get("items", []):
        print(f"{room['title']:<40} {room['id']}")


# ---------------------------------------------------------------------------
# Main workflow
# ---------------------------------------------------------------------------
def main():
    if "--rooms" in sys.argv:
        list_webex_rooms()
        return

    if not ROUTER["password"]:
        sys.exit("ROUTER_PASS is not set. Set it as an environment variable "
                 "(see .env.example) and run the script again.")

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")

    banner("L1 SE NETCONF Automation Tool")
    print("Enter the change details (press Enter to accept the default).")
    interface = ask("Interface to update", DEFAULT_INTERFACE)
    description = ask("New interface description", DEFAULT_DESCRIPTION)
    hostname = ask("New hostname", DEFAULT_HOSTNAME)
    engineer = ask("Your name (L1 SE)", "L1 SE")

    with manager.connect(**ROUTER) as m:
        print(f"\nConnected to {ROUTER['host']}:{ROUTER['port']} "
              f"(session id {m.session_id})")

        # Step 1 - current running-config
        banner("STEP 1: Current running-config (BEFORE changes)")
        before = get_running(m)
        print(before)
        print(f"Saved to {save(f'running_before_{stamp}.xml', before)}")

        # Step 2 - three changes
        banner("STEP 2: Applying three configuration changes")
        results = [
            edit(m, payload_interface_description(interface, description),
                 f"Change 1: description on {interface}"),
            edit(m, payload_loopback(LOOPBACK_NAME, LOOPBACK_IP, LOOPBACK_MASK),
                 f"Change 2: create {LOOPBACK_NAME} {LOOPBACK_IP}/{LOOPBACK_MASK}"),
            edit(m, payload_hostname(hostname),
                 f"Change 3: hostname {hostname}"),
        ]

        # Step 3 - verify each change
        banner("STEP 3: Verifying the changes")
        checks = [
            verify(m, filter_description(interface), [description],
                   "Change 1 - interface description"),
            verify(m, filter_interface(LOOPBACK_NAME), [LOOPBACK_NAME, LOOPBACK_IP],
                   "Change 2 - loopback interface"),
            verify(m, FILTER_HOSTNAME, [hostname], "Change 3 - hostname"),
        ]

        # Step 4 - new running-config + diff
        banner("STEP 4: New running-config (AFTER changes)")
        after = get_running(m)
        print(after)
        print(f"Saved to {save(f'running_after_{stamp}.xml', after)}")

        diff = "".join(difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile="running-config BEFORE", tofile="running-config AFTER"))
        banner("Differences (before -> after)")
        print(diff or "No differences found.")
        save(f"running_diff_{stamp}.txt", diff)

    # Step 5 - Webex notification
    banner("STEP 5: Notifying L1/L2 SEs on Webex Teams")
    all_ok = all(results) and all(checks)
    status = "SUCCESS" if all_ok else "COMPLETED WITH ERRORS"
    message = (
        f"**Network change {status}** on router `{ROUTER['host']}`\n\n"
        f"- Requested by: {engineer}\n"
        f"- Time: {datetime.now():%Y-%m-%d %H:%M:%S}\n"
        f"- Change 1: `{interface}` description set to \"{description}\" "
        f"({'verified' if checks[0] else 'NOT verified'})\n"
        f"- Change 2: `{LOOPBACK_NAME}` created with {LOOPBACK_IP}/{LOOPBACK_MASK} "
        f"({'verified' if checks[1] else 'NOT verified'})\n"
        f"- Change 3: hostname set to `{hostname}` "
        f"({'verified' if checks[2] else 'NOT verified'})\n\n"
        f"Method: NETCONF (port 830) with YANG models ietf-interfaces, "
        f"ietf-ip and Cisco-IOS-XE-native."
    )
    print(message)
    send_webex(message)

    banner(f"Finished: {status}")


if __name__ == "__main__":
    main()
