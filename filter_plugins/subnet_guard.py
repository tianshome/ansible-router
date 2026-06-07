from __future__ import annotations

import ipaddress
from typing import Any, Dict, List, Tuple

from ansible.utils.display import Display


def _parse_network(addr: str) -> ipaddress.IPv4Network | ipaddress.IPv6Network | None:
    try:
        return ipaddress.ip_network(addr.strip(), strict=False)
    except ValueError:
        return None


def filter_overlapping_subnets(
    static_interfaces: Any, ibgp_loopback: Any = None, ipv4_src: Any = None
) -> List[Dict[str, Any]]:
    if not static_interfaces:
        return []

    display = Display()
    seen: list[Tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, str]] = []
    result: List[Dict[str, Any]] = []

    for iface in static_interfaces:
        if not isinstance(iface, dict):
            result.append(iface)
            continue

        iface_name = str(iface.get("name", ""))
        addrs = list(iface.get("addresses") or [])

        if iface_name == "lo" and ibgp_loopback:
            lb_str = str(ibgp_loopback).strip()
            if lb_str and lb_str not in addrs:
                addrs.insert(0, lb_str)

        if iface_name == "lo" and ipv4_src:
            src_str = str(ipv4_src).strip() + "/32"
            if src_str not in addrs:
                addrs.insert(0, src_str)

        filtered_addrs: List[str] = []
        for addr in addrs:
            net = _parse_network(str(addr))
            if net is None:
                filtered_addrs.append(addr)
                continue

            conflict = False
            conflict_name = None
            for seen_net, seen_name in seen:
                if net == seen_net and seen_name != iface_name:
                    conflict = True
                    conflict_name = seen_name
                    break
            if conflict:
                display.warning(
                    f"Dropping address {addr} on {iface_name}: "
                    f"subnet {net} is identical to an address already assigned "
                    f"to a different interface ({conflict_name})"
                )
                continue

            seen.append((net, iface_name))
            filtered_addrs.append(addr)

        filtered_iface = dict(iface)
        filtered_iface["addresses"] = filtered_addrs
        result.append(filtered_iface)

    return result


class FilterModule(object):
    def filters(self):
        return {
            "filter_overlapping_subnets": filter_overlapping_subnets,
        }
