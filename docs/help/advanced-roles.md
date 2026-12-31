# Advanced roles

[Help index](README.md)

Each role has folded sections below the access map. The line next to a title says what is set, so you can read a role without opening anything. **Expand all** opens every section.

Every change here follows the same rule.

> **What this changes:** Nothing until you press **Save changes**. Then it applies at once to everyone with the role.

## Not sure what to allow? Record it

Recording watches what people use and adds it to the role.

1. Give the role to the person under [Users](users.md).
2. Open the role and press **Record**.
3. Let them use AetosOne normally for a few minutes.
4. Press **Stop and keep**, or **Discard** to throw it away.

<img alt="A role that is being recorded" src="images/recording.png" width="640">

> **What this changes:** While it records, everyone with the role has **full access** and nothing is blocked. Record only with people you trust, and stop soon. A restart ends the recording and loses the notes.

Recording only adds access. A **No access** exception still wins, and the message after stopping says which entities that affects.

## Where this role can go

The screens and add-ons in the sidebar. Untick one to hide it and refuse the requests behind it.

This decides which screens open, not what is on them. An open screen still shows only the entities the role allows.

## Dashboards

<img alt="The Dashboards section with Can open, Also grants what is on it and Can edit" src="images/dashboards.png" width="640">

| Column | Meaning |
| --- | --- |
| Can open | The dashboard is in the sidebar and opens |
| Also grants what is on it | The role can **view** everything on the dashboard, also when it is hidden elsewhere. It never gives control |
| Can edit | The role may change the views and cards |

**Can edit** alone does not show the **Edit** button. For that, also tick **Let this role reach AetosOne's own dashboard editor**. The Settings menu then appears too, but pages the role was not given stay closed.

> **What this changes:** With **Also grants what is on it**, anyone who can edit that dashboard can add an entity and so let the role view it. A **No access** exception still wins.

## Details to withhold

Hides single values of an entity that the role can see, such as a location, a door code or an IP address.

1. Press **Hide an attribute**.
2. Choose what it applies to. Empty means every entity.
3. Type the names, with commas between them. `gps_*` covers every name that starts with `gps_`.

## Choices on a select

Limits what may be picked from a drop-down, for example only one name on a list of people.

1. Press **Limit a select**.
2. Pick the drop-down, then the options this role may choose.

The role needs control of the drop-down as well. Other options are refused, and so are "next" and "previous".

## History and Logbook

A role already sees the past of everything it can see. Use these to show the past of an entity **without** showing its live value.

Press **Grant history** or **Grant logbook** and pick what it covers. The two are separate. A **No access** exception still wins.

## Administration

Jobs that normally only an administrator can do.

<img alt="The list of administration jobs" src="images/administration.png" width="640">

> **What this changes:** For any job except notifications, the Settings menu appears for this role. Pages it was not given show in the menu but stay closed.

Be careful with **Automations**, **Scripts** and **Scenes**. They run as AetosOne itself, so whoever can write one can make it do anything. Give those only to people you trust.

The account may also need to be an administrator in AetosOne. See [Troubleshooting](troubleshooting.md#an-editor-or-administrator-cant-save-something).

## When this role applies

Limits the role to days and hours.

1. Press **Add a window**.
2. Choose the days. None means every day.
3. Set **From** and **Until**.

<img alt="A window from Monday to Friday, 9 AM to 5 PM" src="images/hours.png" width="640">

- With several windows, one open window is enough.
- An end before the start runs through midnight, so 22:00 to 06:00 is the night.

> **What this changes:** Outside the window this role gives no access. The person does not go back to their old access. Another role they have still counts.

For access that stops for good, set [an end date](users.md#end-a-guests-access-on-a-date) instead.

## Where the user must be

Makes the role count only while the person is inside the zones you pick, or only while they are outside them.

> **What this changes:** If AetosOne does not know where the person is, the role gives no access. They need a person entry with a device that reports its location.

## Advanced

**Always allow** and **Always deny** take command names, one pattern on each line. **Stored policy** shows the rules as they are saved and can't be edited.

Most roles never need this. [The design notes](../DESIGN.md) explain the checks behind it.
