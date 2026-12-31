# RBAC help

How to decide what each person in the home can see and do. Every page has short steps, a screenshot, and a **What this changes** note.

You need an administrator account to open the RBAC page.

- On AetosOne Core with roles built in: **Settings > People > RBAC**.
- If you installed it by hand: the RBAC entry in the sidebar.

## Start here

| Page | Read it to |
| --- | --- |
| [Getting started](getting-started.md) | Turn roles on and give the first one |

## One page for each tab

| Page | Read it to |
| --- | --- |
| [Overview](overview.md) | See where things stand and check one person's access to one device |
| [Roles](roles.md) | Create, change, clone and delete roles, and use the access map |
| [Users](users.md) | Give a role, take it away, and set the end of a guest's access |
| [Denials](denials.md) | Find out why something was refused |
| [Settings](settings.md) | Change ports, re-read dashboards, and turn roles off |

## Go further

| Page | Read it to |
| --- | --- |
| [Advanced roles](advanced-roles.md) | Limit hours, places, dashboards, details and settings, or record what a role needs |
| [Troubleshooting](troubleshooting.md) | Fix a lockout, an empty dashboard or a refused edit |
| [Editing the help](editing-the-help.md) | Change these pages, add a page, or add a screenshot |

## Words used here

| Word | Meaning |
| --- | --- |
| Role | A set of rules about what someone can see and do |
| Entity | One thing in AetosOne, such as a light, a lock or a sensor |
| Domain | A type of entity, such as `light` or `lock` |
| Exception | A rule in a role that differs from its starting level |
| Denial | A request that a role refused |
| Owner | The first account. It always has full access |

For how it works inside, read [the design notes](../DESIGN.md).
