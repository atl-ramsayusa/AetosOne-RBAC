# Settings

[Help index](README.md)

Most homes never need to change anything here.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/settings-dark.png">
  <img alt="The Settings tab of a hand-installed copy" src="images/settings.png">
</picture>

The screenshot is from a copy installed by hand. On AetosOne Core with roles built in, **Network lockdown** and **Uninstalling** are not shown, and there is a **Turn off roles** button instead.

## Where this answers

| Field | Meaning | Normal value |
| --- | --- | --- |
| Proxy port | The port that browsers and apps use | `8123` |
| Bind address | Which network it answers on. `0.0.0.0` means all | `0.0.0.0` |
| AetosOne host | Where AetosOne itself listens | `127.0.0.1` |
| AetosOne port | The private port of AetosOne | `8124` |

1. Change the field.
2. Press **Save**.
3. Reload the page.

> **What this changes:** The connection drops for a moment. With a new proxy port, everyone has to use the new address. A wrong value can make AetosOne unreachable, so make a backup first.

## Network lockdown

Only on a copy installed by hand. Keep **Manage HTTP configuration** on.

> **What this changes:** When it is on, AetosOne answers only on its own machine, so nobody can go round the roles. When it is off and AetosOne is open to the network, roles are not enforced.

## Re-read dashboards

Press **Re-read dashboards** if a role that carries a dashboard's contents does not follow a change to that dashboard. This normally happens by itself.

> **What this changes:** Access that comes with a dashboard is worked out again. No restart.

## Uninstalling

Only on a copy installed by hand. Keep **Put AetosOne back if this is removed** on.

> **What this changes:** When you remove the integration, AetosOne moves back to its old address and restarts once. When it is off, AetosOne stays off the network after removal, and you need a shell on the machine to get in.

## Turn off roles

Only on AetosOne Core with roles built in.

1. Press **Turn off roles**.
2. Confirm with **Turn off and restart**.

> **What this changes:** Everyone gets back the access they had without roles, also guests whose access has ended. AetosOne restarts once. Your roles, and who has them, are kept for next time.
