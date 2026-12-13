# T19 Code listing for slides and rubric (from l1_netconf_automation.py, branch feature/netconf)

## 1. Connecting to the router over NETCONF (SSH port 830). Settings come from environment variables, so no password is in the code.

Lines 38-46, plus lines 245-247 from main().

```python
ROUTER = {
    "host": os.getenv("ROUTER_HOST", "192.168.56.101"),
    "port": int(os.getenv("ROUTER_PORT", "830")),
    "username": os.getenv("ROUTER_USER", "cisco"),
    "password": os.getenv("ROUTER_PASS", ""),
    "hostkey_verify": False,
    "device_params": {"name": "iosxe"},  # use "csr" on older ncclient versions
    "timeout": 60,
}

# ... in main():
with manager.connect(**ROUTER) as m:
    print(f"\nConnected to {ROUTER['host']}:{ROUTER['port']} "
          f"(session id {m.session_id})")
```

## 2. One edit-config payload: Change 2 creates Loopback100 using ietf-interfaces (name, type, enabled) and the ietf-ip augmentation (ipv4/address).

Starts at line 84.

```python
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
```

## 3. Verify function: reads the change back from the router with get-config and checks the expected values are there.

Starts at line 182.

```python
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
```
