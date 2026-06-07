from __future__ import annotations

import ipaddress
from typing import Any, List, Tuple


def _parse_interface(
    value: Any,
) -> ipaddress.IPv4Interface | ipaddress.IPv6Interface | None:
    raw = str(value).strip()
    if not raw:
        return None

    try:
        return ipaddress.ip_interface(raw)
    except ValueError:
        pass

    try:
        if ":" in raw:
            return ipaddress.ip_interface(f"{raw}/128")
        return ipaddress.ip_interface(f"{raw}/32")
    except ValueError:
        return None


def _ipv6_addresses_from_interfaces(
    static_interfaces: Any,
) -> List[ipaddress.IPv6Address]:
    addresses: List[ipaddress.IPv6Address] = []

    for iface in static_interfaces or []:
        if not isinstance(iface, dict):
            continue
        for addr in iface.get("addresses") or []:
            parsed = _parse_interface(addr)
            if parsed is None or parsed.version != 6:
                continue
            addresses.append(parsed.ip)

    return addresses


def bind_db_ipv6_reverse_pointers(static_interfaces: Any) -> List[str]:
    """
    Extract IPv6 addresses from static_interfaces[*].addresses
    and return sorted reverse-pointer strings without duplicates.
    """
    seen: set[ipaddress.IPv6Address] = set()
    results: List[Tuple[ipaddress.IPv6Address, str]] = []

    for addr in _ipv6_addresses_from_interfaces(static_interfaces):
        if addr in seen:
            continue
        seen.add(addr)
        results.append((addr, addr.reverse_pointer))

    results.sort(key=lambda item: item[0])
    return [ptr for _, ptr in results]


class FilterModule(object):
    def filters(self):
        return {
            "bind_db_ipv6_reverse_pointers": bind_db_ipv6_reverse_pointers,
        }
