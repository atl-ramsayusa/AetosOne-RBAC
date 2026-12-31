# Roles

[Help index](README.md)

The list on the left has every role and how many people have it. Pick one to see or change it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/roles-dark.png">
  <img alt="The Roles tab with the role Child open" src="images/roles.png">
</picture>

## The built-in roles

| Role | What it allows |
| --- | --- |
| Administrator | Everything |
| Editor | See and control everything, and build automations, scripts, scenes, dashboards and helpers. See [the known limits](troubleshooting.md#an-editor-or-administrator-cant-save-something) |
| User | See and control everything. No settings |
| Viewer Only | See everything and control nothing |

Built-in roles can't be edited or deleted. Clone one to change it.

## Create a role

1. Press **New role**.
2. Choose a starting point.
3. Change the **Name** if you like.
4. Adjust what it sees, then press **Save changes**.

<img alt="The starting points: Guest, Child, Cleaner or sitter, Wall tablet and Blank" src="images/new-role.png" width="640">

| Starting point | What it allows |
| --- | --- |
| Guest | Lights and media players. Weather is view only |
| Child | See the home. Control lights, fans and media. No locks, alarm or cameras |
| Cleaner or sitter | Lights and vacuum, Monday to Friday, 09:00 to 17:00 |
| Wall tablet | Control the home, except locks and alarm |
| Blank | Nothing, until you add it |

> **What this changes:** Nothing for anyone yet. A new role counts only after you give it to someone under [Users](users.md).

## Use the access map

**What this role sees** shows each room with a bar.

- Green: view and control
- Blue: view only
- Grey: hidden

To change a room:

1. Tap the room.
2. Choose **Same as role**, **Hidden**, **View** or **Control**.
3. Open **Once saved** to see each entity that gains or loses access.
4. Press **Save changes**.

<img alt="The access map with Office set to View and the list of changes open" src="images/access-map.png" width="640">

Good to know:

- Exceptions for one device or a type of device still count inside the room.
- **Not in a room** can't be tapped. Give those devices an area, or use an exception.
- In a role that starts at **Unfiltered**, **View** and **Control** are greyed out. Change the starting level first.
- Built-in roles show the map but can't be changed.

> **What this changes:** Nothing until you save. Then it applies at once to everyone with the role.

## Add an exception

The map works by room. For anything else, open **Entities: what this role can see**.

1. Set **Every entity** to the level the role starts from.
2. Press **Add exception**.
3. Under **Applies to**, choose areas, domains, entities, devices, labels or floors.
4. Set the **Access**, then pick what it covers.
5. Press **Save changes**.

<img alt="The role Child: read only, control of lights, fans and media, and no access to locks, alarm and cameras" src="images/exceptions.png" width="640">

Inside one role, **No access** always wins.

> **What this changes:** Who can see or control those entities, on every screen. Hidden entities are never sent to that person's browser.

## Save or discard

The bar at the bottom says what the edit will do.

<img alt="The save bar: more access to 3 entities, less access to 1 entity" src="images/save-bar.png" width="640">

- **Save changes** applies the edit at once. No restart is needed.
- **Discard** puts the role back as it was.

## Clone a role

Open the role and press **Clone**. You get a copy with the same rules, named "copy".

> **What this changes:** Nothing for anyone. People keep the original role.

## Delete a role

1. Open the role and press **Delete**.
2. Read the question and confirm.

> **What this changes:** People who had only this role go back to the access of their AetosOne group, which can be **more** than the role gave them. People with an end date are left with no access. This can't be undone.

For hours, places, dashboards and the other sections, see [Advanced roles](advanced-roles.md).
