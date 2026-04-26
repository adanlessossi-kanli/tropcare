"""Strawberry GraphQL context helpers.

Provides access to the current user, database session, and request state
from within GraphQL resolvers.
"""

from __future__ import annotations

import uuid

from strawberry.fastapi import BaseContext
from starlette.requests import Request



class TropCareContext(BaseContext):
    """Custom context injected into every GraphQL resolver."""

    def __init__(self, request: Request) -> None:
        self._request = request

    @property
    def user_id(self) -> str | None:
        return getattr(self._request.state, "user_id", None)

    @property
    def user_role(self) -> str | None:
        return getattr(self._request.state, "user_role", None)

    @property
    def correlation_id(self) -> str | None:
        return getattr(self._request.state, "correlation_id", None)

    @property
    def user_uuid(self) -> uuid.UUID | None:
        uid = self.user_id
        if uid:
            try:
                return uuid.UUID(uid)
            except ValueError:
                return None
        return None

    def require_auth(self) -> uuid.UUID:
        """Raise if not authenticated; return user UUID."""
        uid = self.user_uuid
        if uid is None:
            raise PermissionError("Authentification requise")
        return uid

    def require_role(self, *roles: str) -> uuid.UUID:
        """Raise if user role is not in the allowed set."""
        uid = self.require_auth()
        if self.user_role not in roles:
            raise PermissionError("Permissions insuffisantes")
        return uid


async def get_context(request: Request) -> TropCareContext:
    """Strawberry context getter — called for each GraphQL request."""
    return TropCareContext(request=request)
