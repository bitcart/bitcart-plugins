# Bitcart Plugins Collection

This repository contains source code for official plugins maintained by Bitcart. It does not contain the plugin archives themselves, they are distributed via plugin registry.

# Plugins list:

- Lightning Network + - connect to your external pre-setup lightning node instead of Bitcart's built-in electrum one. (Core Lightning via CLNRest, LND via its REST API and LNDHub are supported). Nodes in a local network or on the same server must be added to `Allowed internal hosts` in server policies (names or IPs, optionally with port, no CIDR)
- Daemons RPC Plugin - exposes daemons RPC to Merchants API (via `server_management` scope) and adds a nice interactive daemons shell
- Ratings plugin - adds ability for customers to rate products on store POS via a simple 5-star system
