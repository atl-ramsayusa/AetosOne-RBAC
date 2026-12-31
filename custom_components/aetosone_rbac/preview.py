"""Answer "what would this role see?" and "why can this person not do that?".

Read-only. Both questions are put to the same compiled roles that judge real
requests, so the answer on screen cannot drift from what is enforced, and
neither stores anything or changes what a request gets back.
"""

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .policy import CompiledRole, Permissions

LEVEL_CONTROL = "control"
LEVEL_READ = "read"
LEVEL_NONE = "none"
_RANK = {LEVEL_NONE: 0, LEVEL_READ: 1, LEVEL_CONTROL: 2}

# How many changed entities are named. The counts are always complete; a list
# longer than this is not one anybody reads in a banner.
MAX_NAMED = 50

type Check = Callable[[str, str], bool]


def _level(check: Check, entity_id: str) -> str:
    """Return how much of one entity a check permits."""
    if check(entity_id, POLICY_CONTROL):
        return LEVEL_CONTROL
    if check(entity_id, POLICY_READ):
        return LEVEL_READ
    return LEVEL_NONE


def _area_lookup(hass: HomeAssistant) -> Callable[[str], str | None]:
    """Return a function giving an entity's area, its own before its device's."""
    entities = er.async_get(hass)
    devices = dr.async_get(hass)

    def area_of(entity_id: str) -> str | None:
        if (entry := entities.async_get(entity_id)) is None:
            return None
        if entry.area_id is not None:
            return entry.area_id
        if entry.device_id is None:
            return None
        device = devices.async_get(entry.device_id)
        return device.area_id if device is not None else None

    return area_of


def _empty_counts() -> dict[str, int]:
    return {LEVEL_CONTROL: 0, LEVEL_READ: 0, LEVEL_NONE: 0}


@callback
def access_map(hass: HomeAssistant, check: Check) -> dict[str, Any]:
    """Count what a check permits, in total and per area."""
    areas = ar.async_get(hass)
    area_of = _area_lookup(hass)
    totals = _empty_counts()
    by_area: dict[str | None, dict[str, int]] = {}
    for entity_id in hass.states.async_entity_ids():
        level = _level(check, entity_id)
        totals[level] += 1
        by_area.setdefault(area_of(entity_id), _empty_counts())[level] += 1

    rows = []
    for area_id, counts in by_area.items():
        area = areas.async_get_area(area_id) if area_id is not None else None
        rows.append(
            {
                "area_id": area.id if area else None,
                "name": area.name if area else None,
                "icon": area.icon if area else None,
                **counts,
            }
        )
    # Named areas in order, and whatever belongs to none of them last.
    rows.sort(key=lambda row: (row["name"] is None, (row["name"] or "").lower()))
    return {"totals": totals, "areas": rows}


@callback
def changes(
    entity_ids: Iterable[str], before: CompiledRole, after: CompiledRole
) -> dict[str, Any]:
    """Return which entities a draft gives more or less access to."""
    gained: list[dict[str, str]] = []
    lost: list[dict[str, str]] = []
    for entity_id in sorted(entity_ids):
        old, new = _level(before.check, entity_id), _level(after.check, entity_id)
        if old == new:
            continue
        bucket = gained if _RANK[new] > _RANK[old] else lost
        bucket.append({"entity_id": entity_id, "from": old, "to": new})
    return {
        "gained": gained[:MAX_NAMED],
        "gained_count": len(gained),
        "lost": lost[:MAX_NAMED],
        "lost_count": len(lost),
    }


@callback
def explain(
    permissions: Permissions,
    held: "list[tuple[CompiledRole, str | None]]",
    entity_id: str,
) -> dict[str, Any]:
    """Say what one person may do with one entity, and which role decided it.

    `held` is every role the person has, with the reason a role is not in force
    right now. `permissions` holds only the ones that are, and it alone decides
    the answer; the rest is there to explain it.
    """
    vetoed = permissions.global_deny_fn is not None and permissions.global_deny_fn(
        entity_id, POLICY_READ
    )
    options = permissions.options_allowed(entity_id)
    return {
        "level": _level(permissions.check_entity, entity_id),
        "pass_through": permissions.pass_through,
        "denied_for_person": vetoed,
        "options": None if options is None else sorted(options),
        "roles": [
            {
                "role_id": role.role_id,
                "name": role.name,
                "inactive": inactive,
                "level": _level(role.check, entity_id),
                "because": role.why(entity_id, POLICY_READ),
            }
            for role, inactive in held
        ],
    }
