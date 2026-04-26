"""GraphQL Subscription resolvers for TropCare.

Uses simple asyncio-based broadcast for pipeline progression,
epidemiological alerts, and notifications.
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import AsyncGenerator

import strawberry
from strawberry.types import Info

from app.graphql.context import TropCareContext
from app.graphql.types import (
    AlerteEpidemioType,
    NotificationType,
    ProgressionPipelineType,
)

# ---------------------------------------------------------------------------
# In-memory broadcast channels (simple asyncio.Queue-based pub/sub)
# ---------------------------------------------------------------------------

_pipeline_subscribers: dict[str, list[asyncio.Queue]] = {}
_alerte_subscribers: list[asyncio.Queue] = []
_notification_subscribers: dict[str, list[asyncio.Queue]] = {}


async def pipeline_broadcast(
    consultation_id: uuid.UUID, etape: str, message: str | None = None
) -> None:
    """Broadcast a pipeline progression event to all subscribers."""
    key = str(consultation_id)
    event = ProgressionPipelineType(
        consultation_id=key,
        etape=etape,
        message=message,
        timestamp=datetime.now(timezone.utc),
    )
    for queue in _pipeline_subscribers.get(key, []):
        await queue.put(event)


async def alerte_broadcast(alerte: AlerteEpidemioType) -> None:
    """Broadcast an epidemiological alert to all subscribers."""
    for queue in _alerte_subscribers:
        await queue.put(alerte)


async def notification_broadcast(user_id: str, notification: NotificationType) -> None:
    """Broadcast a notification to subscribers for a specific user."""
    for queue in _notification_subscribers.get(user_id, []):
        await queue.put(notification)


# ---------------------------------------------------------------------------
# Subscription type
# ---------------------------------------------------------------------------


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def progression_pipeline(
        self, info: Info[TropCareContext, None], consultation_id: strawberry.ID
    ) -> AsyncGenerator[ProgressionPipelineType, None]:
        """Subscribe to pipeline progression events for a consultation."""
        key = str(consultation_id)
        queue: asyncio.Queue[ProgressionPipelineType] = asyncio.Queue()

        if key not in _pipeline_subscribers:
            _pipeline_subscribers[key] = []
        _pipeline_subscribers[key].append(queue)

        try:
            while True:
                event = await queue.get()
                yield event
                # Stop after terminal states
                if event.etape in ("termine", "erreur"):
                    break
        finally:
            _pipeline_subscribers[key].remove(queue)
            if not _pipeline_subscribers[key]:
                del _pipeline_subscribers[key]

    @strawberry.subscription
    async def alerte_epidemio(
        self, info: Info[TropCareContext, None]
    ) -> AsyncGenerator[AlerteEpidemioType, None]:
        """Subscribe to epidemiological alert events."""
        queue: asyncio.Queue[AlerteEpidemioType] = asyncio.Queue()
        _alerte_subscribers.append(queue)

        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            _alerte_subscribers.remove(queue)

    @strawberry.subscription
    async def nouvelle_notification(
        self, info: Info[TropCareContext, None]
    ) -> AsyncGenerator[NotificationType, None]:
        """Subscribe to new notifications for the current user."""
        ctx = info.context
        user_id = str(ctx.require_auth())
        queue: asyncio.Queue[NotificationType] = asyncio.Queue()

        if user_id not in _notification_subscribers:
            _notification_subscribers[user_id] = []
        _notification_subscribers[user_id].append(queue)

        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            _notification_subscribers[user_id].remove(queue)
            if not _notification_subscribers[user_id]:
                del _notification_subscribers[user_id]
