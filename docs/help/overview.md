# Overview

[Help index](README.md)

The first tab shows where things stand and what is worth doing about it.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/overview-dark.png">
  <img alt="The Overview tab with three counters, the access check and a list of suggestions" src="images/overview.png">
</picture>

## The three counters

| Counter | Opens |
| --- | --- |
| People have a role | **Users**. The owner is not counted |
| Roles of your own | **Roles**. Built-in roles are not counted |
| Requests blocked in 24 hours | **Denials** |

## Check someone's access

Use this when something does not work for someone, or to confirm a change.

1. Pick the **Person**.
2. Pick the **Device or entity**.
3. Read the answer. It says what they can do now and which role decides that.
4. Tap the role's name to open it.

<img alt="The answer: Ben can see Garage Door, but not control it, because of the role Child" src="images/check-access.png" width="720">

The coloured edge repeats the answer: green for control, blue for view only, red for no access.

| Reason shown next to a role | What it means |
| --- | --- |
| view and control / view only | The role allows it |
| an exception gives no access | A **No access** exception covers it |
| an exception withholds it | An exception lowers the access |
| does not include it | Nothing in the role covers it |
| view only, because a dashboard they have shows it | The access comes with a dashboard |
| not in force at this hour | The role has [hours](advanced-roles.md#when-this-role-applies), and it is outside them |
| not in force, because of where they are | The role has a [place](advanced-roles.md#where-the-user-must-be) |
| not in force, because their access has ended | The [end date](users.md#end-a-guests-access-on-a-date) has passed |

The check covers access to entities. Command overrides under **Advanced** are separate.

> **What this changes:** Nothing. It only looks.

## Worth a look

This list appears only when there is something to do. It can show:

- a role that is being recorded
- a person whose access has ended
- people without a role
- your own roles that nobody has
- a person who was blocked from the same device three times or more in 24 hours

Press the button on a line to go to the right place.
