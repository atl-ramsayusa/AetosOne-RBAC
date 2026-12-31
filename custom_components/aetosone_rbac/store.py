"""Persistence for roles and user bindings.

AetosOne has no group CRUD API, so `.storage/auth` is left alone entirely
and this integration keeps its own store.
"""

import logging
import uuid
from datetime import UTC, datetime
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import UNDEFINED, UndefinedType
from homeassistant.util import dt as dt_util

from .const import STORAGE_KEY, STORAGE_VERSION
from .policy import ROLE_SCHEMA, default_roles

_LOGGER = logging.getLogger(__name__)

# Stands in for an end that cannot be read, so that it counts as passed.
_LONG_AGO = datetime.min.replace(tzinfo=UTC)


def _stored_end(user_id: str, value: Any) -> datetime:
    """Read when a user's access ends, taking what is unreadable as passed.

    Somebody meant this access to stop. Losing the date can only take it away
    early, never leave it open for good.
    """
    parsed = dt_util.parse_datetime(value) if isinstance(value, str) else None
    if parsed is None or parsed.tzinfo is None:
        _LOGGER.error(
            "The end of access stored for user %s is not a date, so their access "
            "is treated as ended. Set it again under Users",
            user_id,
        )
        return _LONG_AGO
    return parsed


class RbacStore:
    """Roles, user bindings and per-user denials."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialise the store."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, STORAGE_KEY, private=True, atomic_writes=True
        )
        self.roles: dict[str, dict[str, Any]] = {}
        self.bindings: dict[str, list[str]] = {}
        # When a user's roles stop counting. A user in here is never handed back
        # to their AetosOne group: see `Evaluator.async_permissions`.
        self.access_ends: dict[str, datetime] = {}
        self.global_deny: dict[str, dict[str, Any]] = {}
        self._listeners: list[Any] = []

    async def async_load(self) -> None:
        """Load from disk, seeding the predefined roles."""
        data = await self._store.async_load() or {}

        self.roles = dict(default_roles())
        for role_id, role in (data.get("roles") or {}).items():
            # System roles are defined in code; a stored copy never overrides
            # them, mirroring how AetosOne treats its own system groups.
            if role_id in self.roles and self.roles[role_id].get("system_generated"):
                continue
            try:
                self.roles[role_id] = ROLE_SCHEMA(role)
            except vol.Invalid:
                # Skipping one unreadable role is far better than failing setup:
                # that would leave the proxy unbound and, on a loopback-only
                # deployment, cut off every route into AetosOne.
                _LOGGER.exception(
                    "Ignoring stored role %s because it is not valid. Any user "
                    "bound only to this role now has no access at all -- "
                    "rebind them, or delete the role from .storage/%s",
                    role_id,
                    STORAGE_KEY,
                )

        self.bindings = {
            user_id: list(role_ids)
            for user_id, role_ids in (data.get("bindings") or {}).items()
        }
        self.access_ends = {
            user_id: _stored_end(user_id, end)
            for user_id, end in (data.get("access_ends") or {}).items()
        }
        self.global_deny = dict(data.get("global_deny") or {})

    @callback
    def async_add_listener(self, listener: Any) -> None:
        """Register a callback fired whenever stored data changes."""
        self._listeners.append(listener)

    @callback
    def _notify(self) -> None:
        """Tell listeners to drop anything compiled from stored data."""
        for listener in self._listeners:
            listener()

    async def _async_save(self) -> None:
        """Persist and notify."""
        await self._store.async_save(
            {
                # Predefined roles live in code, so only custom ones are written.
                "roles": {
                    role_id: role
                    for role_id, role in self.roles.items()
                    if not role.get("system_generated")
                },
                "bindings": self.bindings,
                "access_ends": {
                    user_id: end.isoformat()
                    for user_id, end in self.access_ends.items()
                },
                "global_deny": self.global_deny,
            }
        )
        self._notify()

    async def async_create_role(self, role: dict[str, Any]) -> dict[str, Any]:
        """Create a custom role."""
        role = dict(role)
        role.setdefault("id", uuid.uuid4().hex)
        role["system_generated"] = False
        validated = ROLE_SCHEMA(role)
        existing = self.roles.get(validated["id"])
        if existing is not None and existing.get("system_generated"):
            # It would replace the predefined role in memory but is never
            # persisted, so a restart would silently undo it.
            raise ValueError(
                f"{validated['id']} is a predefined role and cannot be replaced"
            )
        if existing is not None:
            # A client-supplied id colliding with an existing *custom* role is
            # not a create, it is a replace: every allow/deny rule the
            # existing role had, and every user bound to it, would change out
            # from under them with no confirmation. Editing an existing role
            # goes through async_update_role instead, which the caller has to
            # reach deliberately.
            raise ValueError(f"a role with id {validated['id']!r} already exists")
        self.roles[validated["id"]] = validated
        await self._async_save()
        return validated

    async def async_update_role(
        self, role_id: str, changes: dict[str, Any]
    ) -> dict[str, Any]:
        """Update a custom role."""
        existing = self.roles.get(role_id)
        if existing is None:
            raise KeyError(role_id)
        if existing.get("system_generated"):
            raise ValueError(f"{role_id} is a predefined role and cannot be edited")

        merged = {**existing, **changes, "id": role_id, "system_generated": False}
        validated = ROLE_SCHEMA(merged)
        self.roles[role_id] = validated
        await self._async_save()
        return validated

    async def async_delete_role(self, role_id: str) -> None:
        """Delete a custom role and unbind every user from it.

        A user whose access has an end keeps that end. Left with no role they
        have no access, rather than the wider access of their AetosOne group:
        tidying up a guest's role after a visit must not let the guest back in.
        """
        existing = self.roles.get(role_id)
        if existing is None:
            raise KeyError(role_id)
        if existing.get("system_generated"):
            raise ValueError(f"{role_id} is a predefined role and cannot be deleted")

        del self.roles[role_id]
        for user_id, role_ids in list(self.bindings.items()):
            if role_id in role_ids:
                remaining = [r for r in role_ids if r != role_id]
                # An empty binding would silently fall back to the derived
                # default, so drop the entry and make that explicit.
                if remaining:
                    self.bindings[user_id] = remaining
                else:
                    del self.bindings[user_id]
        await self._async_save()

    async def async_set_binding(
        self,
        user_id: str,
        role_ids: list[str],
        ends: datetime | UndefinedType | None = UNDEFINED,
    ) -> None:
        """Bind a user to a set of roles, for good or until `ends`.

        Leaving `ends` out keeps the end already set, so a caller that does not
        know about it cannot turn temporary access into permanent access.
        """
        unknown = [role_id for role_id in role_ids if role_id not in self.roles]
        if unknown:
            raise KeyError(f"unknown roles: {', '.join(unknown)}")

        if role_ids:
            self.bindings[user_id] = list(role_ids)
            if ends is None:
                self.access_ends.pop(user_id, None)
            elif ends is not UNDEFINED:
                self.access_ends[user_id] = ends
        else:
            self.bindings.pop(user_id, None)
            self.access_ends.pop(user_id, None)
        await self._async_save()

    async def async_set_global_deny(
        self, user_id: str, policy: dict[str, Any] | None
    ) -> None:
        """Set or clear a per-user denial that outranks every role."""
        if policy:
            self.global_deny[user_id] = policy
        else:
            self.global_deny.pop(user_id, None)
        await self._async_save()
