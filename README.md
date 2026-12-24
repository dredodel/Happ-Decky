# Happ Decky

Unofficial Decky Loader plugin for controlling an existing Happ installation from Steam Deck Gaming Mode.

[Русская документация](README.ru.md)

## Features (v0.3.2 beta)

- Launch Happ and manually connect or disconnect.
- View connection state and choose servers exposed by Happ's tray menu.
- Favorites, country flags, and latency-based sorting.
- Measure the active tunnel's HTTPS response time without automatic server switching.
- No automatic VPN connection on startup.

## Requirements and installation

Steam Deck with Decky Loader and a working Linux installation of Happ. The expected executable is `/home/deck/.local/opt/happ/bin/Happ`. [Download HappDecky-0.3.2.zip](https://github.com/dredodel/Happ-Decky/raw/refs/heads/main/releases/HappDecky-0.3.2.zip) and install it through Decky Loader → Settings → Developer → Install Plugin from ZIP. Do not extract the installation ZIP first.

Open Happ Decky, launch Happ if necessary, select a server, and connect manually. The plugin does not include Happ or a VPN subscription.

## Known limitations

- Connection status is inferred from Happ's tray menu and Xray, not a verified end-to-end network connection.
- The server list is limited to items exposed by Happ's menu. A temporary StatusNotifierWatcher may affect other tray icons; it can be disabled in settings.
- Latency is the median HTTPS time to first byte of three requests to `https://1.1.1.1/cdn-cgi/trace`, bound to a detected TUN interface. It is not game ping or throughput. Cloudflare sees the exit address. The plugin cannot establish ownership of the TUN interface or verify the public IP.
- Automatic multi-server tests were removed after Steam connectivity interruptions. Compare manually outside a game; switching servers may interrupt connections.
- The UI is currently Russian. Compatibility with other Happ versions and SteamOS installations is not established.

## Build and tests

```sh
npm ci
npm run build
python3 build_tray.py
python3 -m unittest -v
```

The tests simulate Happ and network responses. Passing tests do not establish device compatibility. Use the installation ZIP above instead of GitHub’s source archive.

## Third-party code

See [THIRD_PARTY.md](THIRD_PARTY.md). This is an independent community project, not affiliated with Happ, Valve or Decky Loader.
