# RTL Custom

An unofficial patch for the web interface of the **MokerLink POE-2G04210GSMX** switch (Realtek RTL8372), firmware **V1.9.1**.

**This repository contains no firmware.** You bring your own copy of the official file, and the patcher turns it into the custom one.
Not affiliated with or endorsed by MokerLink, Hasivo or Realtek.

> [!WARNING]
> Flashing can permanently break your switch, and there is no warranty of any kind. Read "Before you flash" first.

## Yes, this is vibe coded

If you smell vibes, your nose works fine. An AI (Claude) wrote the 8051 assembly, the CSS and most of this README.

The vibes are checked anyway: exact SHA-256 in and out, every changed byte listed, tests in an emulator, then one real switch that still switches.

So read the code, keep a backup, and do not flash this on the switch that runs your hospital.

## What you get

- **Management VLAN**: the switch only answers (web, ping, ARP) on the VLAN you choose. Off by default, and you can only pick the VLAN you are connected through, so you cannot lock yourself out by a typo.
- **New interface**, light or dark, with no images.
- **Port dashboard**: link speed, packets per second with a small graph, totals, errors, VLAN and PoE power.
- **Port names**, kept in your browser only, not in the switch.
- **"Unsaved changes" reminder** with a Save button, for changes made from the same browser.
- Confirmation before power-cycling a PoE port, or rebooting with unsaved changes.
- Uptime and current VLAN on the information page, optional auto-refresh of the port statistics, cable test added to the menu.
- PoE power displayed correctly (the original shows 12.05 W as "12. 5").

Removed: the Chinese language, custom colours and the custom logo.

## Screenshots

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/dashboard-dark.png">
  <img src="docs/dashboard-light.png" alt="Port dashboard: link speed, VLAN, PoE power and traffic of each port">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/management-vlan-dark.png">
  <img src="docs/management-vlan-light.png" alt="Management VLAN page">
</picture>

Taken from the patched firmware running in an emulator, with made-up traffic, PoE and names. On a real switch the menu also has a POE section.

## Goals and strategy

The project started with three goals.

**1. Understand how to restrict the interface to one VLAN.** The original firmware answers on every VLAN. The first job was therefore to map the banked 8051 code and follow a received packet until the firmware knows both its VLAN and its type. The patch hooks the IPv4 and ARP entries of that dispatch table: if the VLAN is not the chosen one, the packet is dropped before the IP stack sees it. Only traffic for the switch's own processor goes through this code, so port-to-port forwarding is untouched. The setting lives in an unused field of the existing configuration, protected by a signature, and anything invalid means "filter off". IGMP is never filtered.

**2. Draw with CSS instead of shipping pictures.** The original used one picture per port state (link up, link down, and so on). Now each port is a single CSS shape, and its colour gives the state. The same drawing works in light and dark mode, stays sharp at any size, and the browser has no image to fetch from a very small web server.

**3. Save space with gzip.** The update file has a fixed size, so every new feature must fit in space that is already there. Browsers can decompress gzip themselves, so the switch only stores and sends the compressed files:

| File | Plain | Stored |
|---|---:|---:|
| `style.css` | 6645 | 2228 |
| `ui.js` | 12350 | 4716 |
| `md5.js` | 7005 | 2070 |

Removing the Chinese texts freed about 11 KB more. A small code analysis (`src/langcn.py`) only erases a text once it has shown that the English interface cannot reach it.

The dashboard follows the same idea: it runs in the browser and reads the existing pages, one request at a time, instead of adding code to the switch.

## Supported file

Only this exact file. The patcher refuses anything else, including other models with the same chip.

| | SHA-256 |
|---|---|
| Official V1.9.1 (input) | `ed05b309b8ba98a38037e4d30ed656448b41505a854ba9ed46c24cc99d9b944b` |
| 1.9.1_custom6 (output) | `04e5f83a5ee440487e8da3402b419cf8b2fe0c4e6a376e8dc6a6f77ac0696309` |

Get the official file from MokerLink. Please do not ask for it, or post it, here.

## Usage

You need Python 3.8 or later, nothing else.

```bash
python3 patch.py POE-2G04210GSMX-V1.9.1.bin
```

It writes `POE-2G04210GSMX-1.9.1_custom6.bin` next to your file. It works offline, never contacts the switch, never overwrites a file, and checks the SHA-256 before and after.

## Before you flash

1. Check that your switch is a **POE-2G04210GSMX** already running **V1.9.1**.
2. Download a configuration backup. Keep it private: it contains your password hash.
3. Keep the official file at hand.
4. Best protection: dump the whole flash chip with a programmer (SOIC-8 clip). The update file does not contain the bootloader, so it cannot replace that dump.
5. Use Tools > Firmware Upgrade, on a wired connection, and do not cut the power.

Then check the login, PoE and your VLANs. If the page looks wrong, force a full reload.

## Test status

| Version | Emulator | Real switch |
|---|---|---|
| **1.9.1_custom6** (this one) | yes | yes, on one switch, since 2026-12-29 |

No detailed report yet on: PoE readings with a powered device, long-term stability, and going back to the official firmware.

## Security

- The interface is still plain HTTP, and the original login is unchanged: the session cookie is the MD5 hash of your user name and password. Anyone able to listen to the traffic can reuse it. Use the management VLAN, a long password that you use nowhere else, and never expose the switch to the Internet.
- The management VLAN filters traffic addressed to the switch itself. It does not change how traffic is forwarded between ports.

## How it works

`patches/*.json` lists every modification: zero a range, copy bytes from your own file, or write new bytes. [CHANGES.md](CHANGES.md) describes each one. The sources are in `src/` and `web/` (comments in French).

To rebuild everything from the sources:

```bash
python3 src/build_fw.py official.bin built.bin
```

The new files are gzip-compressed, so another Python or zlib version may give a working image with a different SHA-256. That is why the published patch is a fixed list. Maintainers then run `src/make_patch.py official.bin built.bin`.

Tests: `python3 tests/test_patch.py [official.bin]` and `node tests/test_ui.mjs`.

## License

MIT for the code in this repository, see [LICENSE](LICENSE). It does not cover the firmware, which belongs to its owners.
The patch includes a recompressed copy of a BSD-licensed MD5 library, see [THIRD_PARTY.md](THIRD_PARTY.md).
