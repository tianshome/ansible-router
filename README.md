# bird-config

An Ansible playbook for rendering BIRD3 configuration for a hub-and-spoke network using Babel (RTT-aware) as the IGP and iBGP for carrying full internet-scale routes.

## Architecture

### Babel (IGP)

- Babel sessions are built from `babel.interfaces` in each host_vars file and use RTT metrics to keep latency low while preventing spoke-spoke discovery with nftables.
- IGP routes live in the default BIRD tables (`master4/master6`) and export only the local prefixes filtered by `prefixes_v4` / `prefixes_v6`.

### iBGP

- Enabled by default via `bgp_enabled`. Uses Babel-learned paths for next-hop resolution with `gateway recursive` and `igp table master{4,6}`, so internal distance influences BGP best-path.
- Runs in dedicated tables (`table_ibgp_v4`/`table_ibgp_v6`) with matching kernel table `bgp_kernel_table_id` (default 789). This keeps full routes out of the main kernel table (254) and out of Babel unless you explicitly change filters.
- iBGP neighbors are auto-discovered across the inventory — no need to manually list peers on both sides.
- Peering is derived automatically: if one router lists another in `ibgp.peers` or `ibgp.rr_clients`, and both have `ibgp` defined, both configs get a session.
- `rr_cluster_id` enables route reflector mode. `rr_clients` lists clients that receive reflected routes with `rr client` set.

`router_name` is the router's iBGP identity used for RR membership / peer matching.

Example iBGP config in host_vars:

```yaml
router_name: rr1

ibgp:
  loopback: fd00::1/128
  rr_cluster_id: 0.0.0.1
  rr_clients:
    - client1
```

Tunable variables (group_vars/all.yml defaults):

- `bgp_asn`: local AS (default 64512)
- `bgp_kernel_table_id`: kernel table used by BGP routes (default 789)

### eBGP

```yaml
ebgp:
  - name: upstream_v6
    local_as: 64513
    src: 2001:db8:1::10
    neighbor: 2001:db8:ffff::1
    neighbor_as: 64515
    password: YOUR_PASSWORD_HERE
    imported_bgp_masks:
      - "[= * 64515 =]"
    rejected_bgp_masks:
      - "[= * 65000 * =]"
```

Each entry creates a separate `protocol bgp` stanza. Use a unique `name` so the protocol IDs remain stable.

Cold potato routing filters are applied on eBGP import. Routes that match any entry in `imported_communities`, `imported_large_communities`, or `imported_bgp_masks` are accepted and tagged with the cold potato large community. Routes that match any entry in `rejected_communities` or `rejected_bgp_masks` are rejected first (these take priority).

On eBGP border routers where egress is allowed, set `v6_border` to `true` to allow import of the default v6 route from main into eBGP from this node. Set `v4_border` to `true` for IPv4 default route propagation.

All routers accept ingress by default.

## Quick Start

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Configure your inventory:**
   - Edit `inventory/hosts.yml` with your routers
   - Create `host_vars/<hostname>.yml` for each router (see examples: `rr1.yml`, `rr2.yml`, `client1.yml`)
   - Edit `group_vars/all.yml` with your ASN, prefixes, and other global settings

3. **Render configs locally (dry run):**
   ```bash
   uv run ansible-playbook render_bird_local.yml
   ```
   Rendered configs are written to `output/<hostname>/bird.conf`.

4. **Apply to routers:**
   ```bash
   uv run ansible-playbook routing.yml
   ```

## Example Topology

The repository includes three example routers:

| Router   | Role              | Cluster ID | Loopback     |
|----------|-------------------|------------|--------------|
| `rr1`    | Route Reflector   | 0.0.0.1    | fd00::1/128  |
| `rr2`    | Route Reflector   | 0.0.0.2    | fd00::2/128  |
| `client1`| RR Client (Border)| —          | fd00::10/128 |

`rr1` and `rr2` peer with each other as full iBGP mesh (both are route reflectors). `client1` is a client of both reflectors and also serves as an eBGP border router.

## Geofeed Utilities

Generate `geofeed.csv` for the routers automatically.

Backbone addresses defined under `static_interfaces` are tied to the `host_vars` file where they are defined, and are exported as `/128` (IPv6) or `/32` (IPv4) even if the addresses are configured as part of a tap interface subnet (e.g. `/96` or `/24`).

Only addresses that are within the `included_subnets` (under `geofeed`) in `group_vars/all.yml` will be included in the geofeed export.

```yaml
geofeed:
  # Everything after suffix: country, region, city, postal_code
  location: US,US-NY,New York,10001
  # Additional prefixes to include.
  # These won't be replaced with /128 but are included verbatim.
  prefixes:
    - 2001:db8:1:100::/64
```

Run:

```bash
uv run ansible-playbook geofeed.yml
```

This writes `geofeed.csv` on the Ansible control node (defaults to `./geofeed.csv`). The section for each router will start with `# {{ router_name }}` if defined, or else just `#`. If a router has exportable prefixes but is missing `geofeed.location`, the file will include a `# WARNING:` line for that router and skip its prefixes until you add a location.

## Reverse DNS (BIND)

Generate a PTR database for every IPv6 address under `static_interfaces`, pointing each address at `<router_name>.<rdns_base_domain>`.

`rdns_base_domain` is defined in `group_vars/all.yml`. The output path defaults to `./output/db.ip6.arpa` (`bind_db_output_path`), TTL defaults to `bind_db_default_ttl`, and the file is rendered on the control node only.

Run:

```bash
uv run ansible-playbook bind_db.yml
```

## Other Playbooks

| Playbook | Purpose |
|----------|---------|
| `routing.yml` | Deploy full BIRD config to routers |
| `render_bird_local.yml` | Render bird.conf locally for inspection |
| `configure-ipv6.yml` | Configure static IPs and iproute2 rules |
| `ip_rules.yml` | Apply iproute2 rules only |
| `nftables.yml` | Apply nftables firewall rules |
| `onlypeers.yml` | Deploy OnlyPeers.py traceroute service |
| `looking_glass.yml` | Deploy looking glass agent |
| `platform_packages.yml` | Install platform packages |
| `bgp_communities.yml` | Generate BGP communities CSV |
| `geofeed.yml` | Generate geofeed CSV |
| `bind_db.yml` | Generate BIND reverse DNS database |

## License

Replace with your chosen license.
