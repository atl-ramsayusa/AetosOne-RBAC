"""Ready-made starting points for a new role.

A blank role sees nothing, which is safe and is also a hard place to begin. Each
of these is an ordinary custom role: creating one stores a copy the
administrator edits and assigns like any other, and nobody holds it until then.
Nothing here is consulted when a request is judged.
"""

from typing import Any

from homeassistant.auth.permissions.const import (
    CAT_ENTITIES,
    POLICY_CONTROL,
    POLICY_READ,
    SUBCAT_ALL,
)
from homeassistant.auth.permissions.entities import ENTITY_DOMAINS

_CONTROL = {POLICY_READ: True, POLICY_CONTROL: True}
_READ = {POLICY_READ: True}

# Where someone is, on the two domains that say so. The zones are left alone:
# they carry the same attribute names, and the frontend needs them to draw home.
_HIDE_WHEREABOUTS = {
    "rules": [
        {
            "target": ENTITY_DOMAINS,
            "ids": ["person", "device_tracker"],
            "names": ["latitude", "longitude", "gps_accuracy"],
        }
    ]
}


def starters() -> list[dict[str, Any]]:
    """Return the starting points, in the order the panel offers them."""
    return [
        {
            "id": "guest",
            "icon": "mdi:account-clock",
            "name": "Guest",
            "summary": "Lights and media only. Everything else stays hidden.",
            "role": {
                "name": "Guest",
                "description": "Lights and media only.",
                "allow": {
                    CAT_ENTITIES: {
                        ENTITY_DOMAINS: {
                            "light": _CONTROL,
                            "media_player": _CONTROL,
                            "weather": _READ,
                        }
                    }
                },
                "apps": {"deny": ["history", "logbook", "map", "energy"]},
            },
        },
        {
            "id": "child",
            "icon": "mdi:teddy-bear",
            "name": "Child",
            "summary": (
                "Sees the home and controls lights, fans and media. No locks, "
                "alarm, cameras or whereabouts."
            ),
            "role": {
                "name": "Child",
                "description": "Controls lights, fans and media.",
                "allow": {
                    CAT_ENTITIES: {
                        SUBCAT_ALL: _READ,
                        ENTITY_DOMAINS: {
                            "light": _CONTROL,
                            "fan": _CONTROL,
                            "media_player": _CONTROL,
                        },
                    }
                },
                "deny": {
                    CAT_ENTITIES: {
                        ENTITY_DOMAINS: {
                            "lock": True,
                            "alarm_control_panel": True,
                            "camera": True,
                        }
                    }
                },
                "attributes": _HIDE_WHEREABOUTS,
                "apps": {"deny": ["history", "logbook", "map"]},
            },
        },
        {
            "id": "helper",
            "icon": "mdi:broom",
            "name": "Cleaner or sitter",
            "summary": (
                "Lights and vacuum, on weekdays from 09:00 to 17:00. No access "
                "outside those hours."
            ),
            "role": {
                "name": "Cleaner or sitter",
                "description": "Lights and vacuum during working hours.",
                "allow": {
                    CAT_ENTITIES: {
                        ENTITY_DOMAINS: {"light": _CONTROL, "vacuum": _CONTROL}
                    }
                },
                "apps": {"deny": ["history", "logbook", "map", "energy"]},
                "schedule": {
                    "rules": [
                        {
                            "days": ["mon", "tue", "wed", "thu", "fri"],
                            "start": "09:00",
                            "end": "17:00",
                        }
                    ]
                },
            },
        },
        {
            "id": "tablet",
            "icon": "mdi:tablet-dashboard",
            "name": "Wall tablet",
            "summary": (
                "Controls the home from a shared screen. No locks, alarm, "
                "history or whereabouts."
            ),
            "role": {
                "name": "Wall tablet",
                "description": "A shared screen on the wall.",
                "allow": {CAT_ENTITIES: {SUBCAT_ALL: _CONTROL}},
                "deny": {
                    CAT_ENTITIES: {
                        ENTITY_DOMAINS: {"lock": True, "alarm_control_panel": True}
                    }
                },
                "attributes": _HIDE_WHEREABOUTS,
                "apps": {"deny": ["history", "logbook", "map"]},
            },
        },
    ]
