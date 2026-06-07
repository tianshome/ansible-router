# Network Topology

Consider a network in a hub-and-spoke topology, where all spoke/satellite routers at each hub share the same L2 interface, and the goal is to prevent spoke routers from directly identifying each other as a neighbor. At the same time, the metric of each neighbor should be assigned based on RTT to minimize the latency across the network.

This repository contains an ansible playbook for setting up OSPF to achieve the spoke-spoke isolation feature. However, because of bird implementation limitations, it isn't possible to set per-neighbor OSPF weights/costs.

The L2 switch at each hub is not able to block broadcast/multicast messages between connected spokes. (iptables/nftables do not affect the L2 switch) Hence, the nftable rules might need to be applied at spokes as well to filter out babel messages from other spokes.

Bird also implements the babel protocol, which automatically determines per-neighbor costs from RTT. However, unlike OSPF, bird does not directly support spoke-spoke isolation on its own. Additional nftables rules based on "neighbors" info listed within each host_vars keep spokes separate. 

The interface naming follows these rules:
- `tap_default` is always a "hub" device. The associated "neighbors" are all spokes. (You may define a new boolean property to distinguish between hub-side and spoke-side interfaces.) 
- all other devices `tap_[a-z]{4}[0-9]` is always a device on the spoke side. For spoke devices, there would be only one "neighbor", which would be the hub.

# Preferred Way to Implement a new feature

Try to minimize modifications required for the existing host_vars/ config files. 

You should not edit host_vars/ files directly. If changes are required, remind the user to make these changes manually.

Follow the folder structure and use the `roles` folder- tasks, default values, and templates.

# Documentation regarding bird3

Bird3 documentation is available under `references`.