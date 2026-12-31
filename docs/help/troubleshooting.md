# Troubleshooting

[Help index](README.md)

Start with [Check someone's access](overview.md#check-someones-access). If that does not explain it, look at [Denials](denials.md).

## I locked myself out

Sign in as the owner. The owner always has full access. Then change the role or take it away under [Users](users.md).

## Dashboards open but are empty

The role can see no entities. Opening a dashboard and seeing what is on it are separate.

Either allow the rooms on [the access map](roles.md#use-the-access-map), or tick [Also grants what is on it](advanced-roles.md#dashboards).

## Someone sees nothing at all

Check these in order:

1. Has [their access ended](users.md#end-a-guests-access-on-a-date)?
2. Is it outside the [hours](advanced-roles.md#when-this-role-applies) of the role?
3. Does the role depend on a [place](advanced-roles.md#where-the-user-must-be)?

The access check names each of these.

## Someone sees more than the role allows

- They have a second role. Roles add up.
- The role is being [recorded](advanced-roles.md#not-sure-what-to-allow-record-it).
- A dashboard brings its contents with it.
- They have no role, so the access of their AetosOne group counts.

## An Editor or Administrator can't save something

There are two causes.

**The account is not an administrator in AetosOne.** AetosOne checks this itself, so a role alone is not enough. In AetosOne, open the user under **Settings > People** and turn on **Administrator**. If the person then has no role, they are a full administrator, so give the role first.

**The Editor role refuses the request.** In the current version an Editor can save an automation that names its devices, but these are refused with "Your role does not allow that action":

- saving a scene
- creating a helper
- creating a dashboard
- saving an automation that names no entity

Until that changes, someone who has to do this needs the **Administrator** role.

## "Roles are not applied yet"

AetosOne can still be reached without going through the roles. Open **Settings** on the RBAC page, and look at the repairs in AetosOne. If a repair says that the move was undone, reload the integration under **Settings > Devices & services**. AetosOne restarts once.

## "Cloud remote access bypasses roles"

People who come in through the cloud are not held to a role. Turn remote access off, or allow it only for accounts that should have full access.

## Assist or a camera card does not work

People with a limited role can't use Assist, or picture cards that show a camera. This is a known limit.

## What roles do not cover

- Automations, scripts, add-ons and most webhooks
- Cloud remote access
- Anyone with a shell on the machine
