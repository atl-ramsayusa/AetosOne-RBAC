# Denials

[Help index](README.md)

Look here when someone says that something stopped working. The person only sees that they have no permission. The details are kept here.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/denials-dark.png">
  <img alt="The Denials tab with five refused requests" src="images/denials.png">
</picture>

## Find out why something was refused

1. Ask the person to try again, then press **Refresh**.
2. Type their name, a command or an entity in **Filter denials**, or tap a reason.
3. Read the **Why** column.
4. Press **Check access** on the line to see which role decides it.
5. If they should have access, change that role under [Roles](roles.md).

> **What this changes:** Nothing. The list only shows what happened. It has no button that gives access.

## What the reasons mean

| Reason | Meaning | What to do |
| --- | --- | --- |
| Not allowed to use that command | It is a job for administrators | Tick the job under [Administration](advanced-roles.md#administration), if they should do it |
| No access to that entity | The role hides the entity or allows only viewing | Change the room or add an exception |
| No access to that dashboard, add-on or screen | It is unticked in the role | Tick it under [Where this role can go](advanced-roles.md#where-this-role-can-go) or [Dashboards](advanced-roles.md#dashboards) |
| Request did not say what it would touch | The request could reach anything, so it is refused | See [Troubleshooting](troubleshooting.md#an-editor-or-administrator-cant-save-something) |
| Permission derivation unavailable | Roles can't read this AetosOne version, so everything is refused | Sign in as the owner and check for an update |

## Good to know

- `×4` means the same request was refused four times in a row.
- The tab shows the latest 100 lines. A restart clears them.
- Some denials are normal. An app may ask for something the role hides, without the person noticing.
- Each denial also fires the event `aetosone_rbac_denied`, which you can use in an automation.
