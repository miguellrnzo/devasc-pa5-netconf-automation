"""T08 helper: list the router's YANG models and download the schema files.

Run on the DEVASC VM:  python3 t08_yang_models.py
Then:                  pyang -f tree ietf-interfaces.yang
                       pyang -f tree ietf-ip.yang ietf-interfaces.yang
"""
from getpass import getpass
from ncclient import manager

HOST = input("Router IP [192.168.56.104]: ") or "192.168.56.104"
USER = input("Username [cisco]: ") or "cisco"
PASS = getpass("Password: ")

WANTED = ("ietf-interfaces", "ietf-ip", "Cisco-IOS-XE-native")
# ietf-ip and ietf-interfaces import these, so pyang needs them in the same folder
SCHEMAS = ("ietf-interfaces", "ietf-ip", "ietf-yang-types", "ietf-inet-types")

with manager.connect(host=HOST, port=830, username=USER, password=PASS,
                     hostkey_verify=False, device_params={"name": "iosxe"},
                     timeout=60) as m:
    print("\n=== Supported models we care about ===")
    for cap in m.server_capabilities:
        if any(w in cap for w in WANTED):
            print(cap)

    print("\n=== Downloading schema files ===")
    for name in SCHEMAS:
        text = m.get_schema(name).data
        with open(f"{name}.yang", "w") as f:
            f.write(text)
        print(f"saved {name}.yang")

print("\nDone. Now run the pyang commands at the top of this file.")
