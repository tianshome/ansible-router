# Operations

This repository manages BIRD router configuration using Ansible.

## Inventory

- Routers are listed under `inventory/hosts.yml` in the `routers` group.
- Per-router variables (router ID, OSPF neighbors, etc.) live in `host_vars/<hostname>.yml`.

## Setting up Python on target servers

Set up Python on each server.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
export PYTHON_VERSION="3.12.12"

env "UV_PYTHON_INSTALL_DIR=/opt/python" \
     uv python install "${PYTHON_VERSION}" --install-dir=/opt/python

sudo ln -sf /opt/python/cpython-${PYTHON_VERSION}-*/bin/python3.12 /usr/bin/python3
```

Install bird3 on each server.

```bash
sudo apt install -y wget ca-certificates apt-transport-https

wget -O - https://pkg.labs.nic.cz/doc/scripts/enable-repo-cznic-labs.sh \
  | sudo bash -s - bird3

sudo apt install bird3
```

## Applying configuration with ansible-playbook

From a control machine with SSH access to the routers:

```bash
ansible-playbook -i inventory/hosts.yml routing.yml
```

This will:

- Render `/etc/bird/bird.conf` from `roles/bird3/templates/bird.conf.j2`
- Run `bird -p -c /etc/bird/bird.conf` to validate syntax
- Reload the BIRD service if validation succeeds

## Using ansible-pull on each router

To avoid SSH fan-out, each router can periodically `ansible-pull` this repo.

Example systemd unit (`/etc/systemd/system/bird-ansible-pull.service`):

```ini
[Unit]
Description=Apply BIRD config via ansible-pull

[Service]
Type=oneshot
ExecStart=/usr/bin/ansible-pull       -U https://github.com/your-org/network-bird3-config.git       -C main       -d /opt/ansible       routing.yml
```

Timer (`/etc/systemd/system/bird-ansible-pull.timer`):

```ini
[Unit]
Description=Run bird-ansible-pull periodically

[Timer]
OnBootSec=5min
OnUnitActiveSec=5min
Unit=bird-ansible-pull.service

[Install]
WantedBy=timers.target
```

Enable and start:

```bash
systemctl enable --now bird-ansible-pull.timer
```

Adjust:

- `bird_service_name` in `group_vars/all.yml` if needed (e.g. `bird2`, `bird3`)
- `bird_config_path` if your distribution uses a different default.
