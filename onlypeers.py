#!/usr/bin/env python3
"""
FastAPI implementation comparable to the provided Go server, with minimized logic
and a single f-string response template (no incremental lines.append building).

Example usage:
  uvicorn onlypeers:app --host 127.0.0.1 --port 8000
  # Front this with NGINX for TLS termination and real client IP headers.
"""

from __future__ import annotations

import ipaddress
import os
import subprocess
from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse

app = FastAPI()

ROUTER_RDNS = os.getenv("ROUTER_RDNS", "unknown")
TRACEROUTE_FWMARK = os.getenv("TRACEROUTE_FWMARK")


def _valid_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


def get_client_ip(request: Request) -> str:
    """
    Mirrors the Go logic:
    1) X-Forwarded-For: may contain multiple IPs; use the first
    2) X-Real-IP
    3) request.client.host (socket peer)
    """
    xff = request.headers.get("x-forwarded-for")
    if xff:
        # Split on comma, take first, trim whitespace
        first = xff.split(",")[0].strip()
        first_ip = _valid_ip(first)
        if first_ip:
            return first_ip

    xri = request.headers.get("x-real-ip")
    if xri:
        xri_ip = _valid_ip(xri.strip())
        if xri_ip:
            return xri_ip

    if request.client and request.client.host:
        host_ip = _valid_ip(request.client.host)
        if host_ip:
            return host_ip

    return "127.0.0.1"


def sh(args: list[str], timeout: int) -> tuple[int, str]:
    try:
        p = subprocess.run(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=timeout,
            check=False,
        )
        return p.returncode, p.stdout
    except FileNotFoundError:
        return 127, f"Command not found: {' '.join(args)}\n"
    except subprocess.TimeoutExpired:
        return 124, f"Command timed out after {timeout}s: {' '.join(args)}\n"
    except Exception as e:
        return 1, f"Command failed: {' '.join(args)}\nError: {e}\n"


def bird_for(ip: str) -> str:
    code, out = sh(
        ["birdc", "show", "route", "all", "table", "table_ibgp_v6", "for", ip],
        timeout=8,
    )
    if code != 0:
        return (
            f"Error querying BGP route: birdc command failed (exit {code}).\n"
            "Make sure birdc is installed and running with proper permissions.\n"
        )
    # drop lines with "via" before "on" (when both present)
    # drop lines containing "BGP.next_hop"
    keep = []
    for line in out.splitlines():
        via_i, on_i = line.find("via"), line.find("on")
        if via_i != -1 and on_i != -1 and via_i < on_i:
            continue
        if "BGP.next_hop" in line:
            continue
        keep.append(line)
    return "\n".join(keep) + ("\n" if keep else "")


def trace_to(ip: str) -> str:
    cmd = ["traceroute", "-n", "-m", "15", "-w", "1", ip]
    if TRACEROUTE_FWMARK:
        cmd += [f"--fwmark={TRACEROUTE_FWMARK}"]

    code, out = sh(cmd, timeout=20)
    if code != 0:
        return (
            f"Error during traceroute: traceroute command failed (exit {code}).\n"
            "Traceroute may not be available or the target may be unreachable.\n"
        )
    return out


@app.get("/", response_class=PlainTextResponse)
async def root(request: Request, query: str | None = None) -> PlainTextResponse:
    ip = _valid_ip(query) or get_client_ip(request)
    headers = "\n".join(f"{k}: {v}" for k, v in request.headers.items())

    body = f"""OnlyPeers.py 200 OK.
Router: {ROUTER_RDNS}
---
IP: {ip}
---
Bird Response:
---
{bird_for(ip)}---
Traceroute:
---
{trace_to(ip)}---
HTTP Headers:
---
{headers}
---
Inspirations from LOLINYA TECHNOLOGY LTD OnlyPeers (https://github.com/LoliNya-Network/onlypeers)
"""
    return PlainTextResponse(content=body, media_type="text/plain; charset=utf-8")
