from __future__ import annotations

import ipaddress
from typing import Any, Iterable, List


def _parse_allowed_networks(included_subnets: Any) -> List[ipaddress._BaseNetwork]:
    allowed: List[ipaddress._BaseNetwork] = []
    for item in included_subnets or []:
        try:
            allowed.append(ipaddress.ip_network(str(item), strict=False))
        except ValueError:
            continue
    return allowed


def _is_ip_in_allowed(
    ip: ipaddress._BaseAddress, allowed: List[ipaddress._BaseNetwork]
) -> bool:
    if not allowed:
        return False
    for net in allowed:
        if ip.version == net.version and ip in net:
            return True
    return False


def _is_net_allowed(
    net: ipaddress._BaseNetwork, allowed: List[ipaddress._BaseNetwork]
) -> bool:
    if not allowed:
        return False
    for parent in allowed:
        if net.version == parent.version and net.subnet_of(parent):
            return True
    return False


def _parse_interface(value: Any) -> ipaddress.IPv4Interface | ipaddress.IPv6Interface:
    raw = str(value).strip()
    try:
        return ipaddress.ip_interface(raw)
    except ValueError:
        if ":" in raw:
            return ipaddress.ip_interface(f"{raw}/128")
        return ipaddress.ip_interface(f"{raw}/32")


def _sort_networks(networks: Iterable[str]) -> List[str]:
    def key(s: str):
        net = ipaddress.ip_network(s, strict=False)
        return (net.version, net.network_address.packed, net.prefixlen)

    return sorted(set(networks), key=key)


def _parse_prefixlen(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def geofeed_interface_prefixes(
    static_interfaces: Any, included_subnets: Any
) -> List[str]:
    """
    Extract per-address host prefixes from static_interfaces[*].addresses.

    - IPv6 addresses become /128
    - IPv4 addresses become /32
    - Only addresses within geofeed.included_subnets are kept
    """
    allowed = _parse_allowed_networks(included_subnets)
    results: List[str] = []

    for iface in static_interfaces or []:
        if not isinstance(iface, dict):
            continue
        for addr in iface.get("addresses") or []:
            try:
                ipif = _parse_interface(addr)
            except ValueError:
                continue
            if not _is_ip_in_allowed(ipif.ip, allowed):
                continue
            host_prefixlen = 32 if ipif.version == 4 else 128
            host_net = ipaddress.ip_network(f"{ipif.ip}/{host_prefixlen}", strict=False)
            results.append(str(host_net))

    return _sort_networks(results)


def geofeed_filter_prefixes(prefixes: Any, included_subnets: Any) -> List[str]:
    """
    Normalize and filter arbitrary prefixes (e.g. geofeed.prefixes).

    Prefixes are kept verbatim in length, but normalized to a canonical string,
    and only kept if the prefix is fully within geofeed.included_subnets.
    """
    allowed = _parse_allowed_networks(included_subnets)
    results: List[str] = []

    for item in prefixes or []:
        raw = str(item).strip()
        if not raw:
            continue
        try:
            net = ipaddress.ip_network(raw, strict=False)
        except ValueError:
            continue
        if not _is_net_allowed(net, allowed):
            continue
        results.append(str(net))

    return _sort_networks(results)


def geofeed_sort_prefixes(prefixes: Any) -> List[str]:
    """
    Stable ordering + de-duplication for already-selected prefixes.
    """
    return _sort_networks([str(p).strip() for p in (prefixes or []) if str(p).strip()])


def geofeed_filter_prefixlen(
    prefixes: Any, max_v4_prefixlen: Any = 24, max_v6_prefixlen: Any = 64
) -> List[str]:
    """
    Filter prefixes by maximum prefix length for IPv4/IPv6.
    """
    max_v4 = _parse_prefixlen(max_v4_prefixlen, 24)
    max_v6 = _parse_prefixlen(max_v6_prefixlen, 64)
    results: List[str] = []

    for item in prefixes or []:
        raw = str(item).strip()
        if not raw:
            continue
        try:
            net = ipaddress.ip_network(raw, strict=False)
        except ValueError:
            continue
        max_len = max_v4 if net.version == 4 else max_v6
        if net.prefixlen <= max_len:
            results.append(str(net))

    return _sort_networks(results)


def geofeed_apply_overrides(
    prefixes: Any, overrides: Any, default_location: Any = ""
) -> List[dict]:
    """
    Apply geofeed location overrides per-prefix.

    Returns a list of {"prefix": str, "location": str} entries, preserving input order.
    """
    base_location = "" if default_location is None else str(default_location)
    parsed_overrides: List[tuple[List[ipaddress._BaseNetwork], str]] = []

    for override in overrides or []:
        if not isinstance(override, dict):
            continue
        location = override.get("location")
        if location is None:
            continue
        location_str = str(location)
        if not location_str.strip():
            continue
        allowed = _parse_allowed_networks(override.get("included_subnets"))
        if not allowed:
            continue
        parsed_overrides.append((allowed, location_str))

    entries: List[dict] = []
    for item in prefixes or []:
        raw = str(item).strip()
        if not raw:
            continue
        try:
            net = ipaddress.ip_network(raw, strict=False)
        except ValueError:
            continue
        location = base_location
        for allowed, override_location in parsed_overrides:
            if _is_net_allowed(net, allowed):
                location = override_location
                break
        entries.append({"prefix": str(net), "location": location})

    return entries


class FilterModule(object):
    def filters(self):
        return {
            "geofeed_interface_prefixes": geofeed_interface_prefixes,
            "geofeed_filter_prefixes": geofeed_filter_prefixes,
            "geofeed_filter_prefixlen": geofeed_filter_prefixlen,
            "geofeed_sort_prefixes": geofeed_sort_prefixes,
            "geofeed_apply_overrides": geofeed_apply_overrides,
        }
