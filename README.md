# AetosOne RBAC

Roles for the people in the house. You decide what each user can see and do in AetosOne, and give them that role. Folder and domain: `aetosone_rbac`.

Powered by [www.aetostechlabs.com](https://www.aetostechlabs.com)

> **Alpha.** It has had no outside security audit. Try it on a test AetosOne before one your home depends on.

**[Help with screenshots](docs/help/README.md)**: roles, guests, the access map, denials and settings, step by step.

## What a role decides

| | |
| --- | --- |
| **What they see** | By area, floor, label, domain or single device |
| **How much** | Look only, or look and control |
| **Hidden details** | Attributes such as a location or a door code |
| **Where they can go** | Which dashboards, add-ons and screens are in the sidebar |
| **Choices** | Which options of a drop-down they may pick |
| **The past** | History and logbook, per entity |
| **When and where** | Days and hours, or which zone the person must be in |
| **What they can change** | Nothing, everything, or parts of the settings |

Hidden devices are never sent to that user's browser. Four roles are built in: Administrator, Editor, User and Viewer Only. Clone one to change it. The owner account always keeps full access, and a user without a role keeps the access they have now.

## How it works

AetosOne RBAC answers on the port everyone uses now (8123) and passes on only what a role allows. AetosOne itself moves to `127.0.0.1:8124`, where the network can't reach it. [docs/DESIGN.md](docs/DESIGN.md) has the details.

## Requirements

- AetosOne Core 2026.12 or newer. Tested on 2026.12.3.
- AetosOne must not hold the HTTPS certificate itself. A reverse proxy in front of it is fine.

## Use

AetosOne Core includes AetosOne RBAC, so there is nothing to install.

1. Open **Settings > People** and choose the **RBAC** tab.
2. Press **Turn on roles**. AetosOne moves and restarts once, and comes back on the same address.
3. Under **Roles**, press **New role** and start from Guest, Child, Cleaner or sitter, Wall tablet or a blank one. Or clone a built-in role.
4. Give it to someone under **Users**. For a guest, choose **Set when access ends**.

When the end passes, the person can still sign in but sees and controls nothing, also on a page that was already open. It uses the clock of the home. They stay locked out until you change the end, even if you delete the role. Taking the role away yourself gives them back the access of their AetosOne group, so leave it on or delete the user.

**What this role sees** shows, room by room, what the role can control, view or not see. Tap a room to change its access. The picture follows your edits, and the bar at the bottom says how many entities gain or lose access before you save.

When something does not work for someone, use **Check someone's access** on the **Overview**. Pick the person and the device, and it says what they can do and which role decides that. It covers entity access; command overrides under **Advanced** are separate.

To stop, press **Turn off roles** on the **Settings** part of the same tab. AetosOne moves back and restarts once. Your roles, and who has them, are kept for the next time.

Only administrators can open the tab or turn roles on and off.

## Install on a Core without the tab

1. Make a backup.
2. In the **Marketplace**, open the menu, choose **Custom repositories**, add `https://github.com/atl-ramsayusa/AetosOne-RBAC` with the type **Integration**, download **AetosOne RBAC** and restart. Without the Marketplace, copy `custom_components/aetosone_rbac` to `config/custom_components/` and restart.
3. Go to **Settings > Devices & services > Add integration** and pick **AetosOne RBAC**.
4. Accept the offer to move AetosOne. It restarts once and comes back on the same address.
5. Open **AetosOne RBAC** in the sidebar, clone a role, and assign it under **Users**.

After an update to a Core that includes it, the built-in copy takes over with the same roles and settings, and the page moves to **Settings > People**. The copy in `config/custom_components/` is no longer loaded.

If AetosOne does not come back, it undoes the move by itself within five minutes. A slow start is fine: the proxy opens as soon as AetosOne answers, not when every integration has loaded. A move that was undone is not repeated until you reload the integration. Removing the integration also moves it back. Roles are kept.

## What it does not cover

- Automations, scripts, add-ons and most webhooks reach AetosOne another way, so no role applies to them.
- Cloud remote access bypasses it. The integration shows a repair when that is on.
- Anyone with a shell on the machine can get past it.
- Restricted users can't use Assist, or picture cards that show a camera.

## Development

```bash
python3.14 -m venv .venv
.venv/bin/pip install -r requirements-test.txt ruff
.venv/bin/python testsupport/install_integration_requirements.py
.venv/bin/python -m pytest -n auto
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

The Python package `homeassistant`, API paths, manifest keys and the names other devices look for keep their technical names. The integration does not load without them.

AetosOne Core gives its own actions the name `aetosone` and still accepts `homeassistant`. A rule for one name covers both; `tests/test_action_names.py` checks that.

## Release

Every push and pull request runs the tests, lint, a syntax check of the panel, and the Marketplace and integration manifest checks. To publish, raise `version` in `manifest.json`, merge, then run the **Release** workflow from the Actions tab on `main` and type that version. It runs every check again and only then creates the GitHub release, which the Marketplace offers as the version to install. It needs no extra secrets.

## Origin and licence

Based on [ha-rbac](https://github.com/FezVrasta/ha-rbac) 0.30.1 (commit `81ef1b1`) by Federico Zivolo, under the [MIT licence](LICENSE), which must stay with every copy. The version is the original's plus our build number. Issue numbers such as `#83` in the code are the original's.
