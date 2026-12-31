# Getting started

[Help index](README.md)

Before you start, make a backup. Roles are still marked alpha, so try them on a test system first if your home depends on this one.

## Turn roles on

On AetosOne Core with roles built in:

1. Open **Settings > People** and choose the **RBAC** tab.
2. Press **Turn on roles**, then **Turn on and restart**.
3. Wait. The page continues by itself after the restart.

If you installed the integration by hand, follow [the install steps in the README](../../README.md#install-on-a-core-without-the-tab). Setup then asks about the move. Leave **Move AetosOne for me** on.

<img alt="The setup step that offers to move AetosOne to port 8124" src="images/setup-move.png" width="520">

> **What this changes:** AetosOne restarts once and keeps its address. Nobody loses access, because nobody has a role yet. If AetosOne does not come back, it undoes the move within five minutes.

## Give the first role

Start with one person.

1. Open **Roles** and press **New role**.
2. Choose a starting point, such as **Guest**.
3. Look at **What this role sees**. Change a room if you need to, then press **Save changes**.
4. Open **Users** and tap the new role under the person's name.
5. Press **Save**.
6. Open **Overview** and use **Check someone's access** to confirm it.

> **What this changes:** Only that person is affected, and at once. They don't need to sign in again.

This is the home page of someone with the **Guest** role. Locks, cameras and climate are gone, because the role allows only lights, media and weather.

<img alt="A guest's home page with only lights, media players and weather" src="images/guest-view.png" width="720">

## Good to know

- The owner always has full access. If a role locks you out, sign in as the owner.
- A person without a role keeps the access their AetosOne group gives them.
- Automations and scripts are not limited by roles.

Next: [Roles](roles.md) or [Users](users.md).
