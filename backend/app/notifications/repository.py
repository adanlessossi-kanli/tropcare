"""Notifications repository — async CRUD operations via SQLAlchemy."""

import uuid
from datetime import datetime, timezone

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Notification, Utilisateur


# ---------------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------------


async def create_notification(
    db: AsyncSession,
    *,
    utilisateur_id: uuid.UUID,
    type: str,
    titre: str,
    message: str,
    entite_type: str | None = None,
    entite_id: uuid.UUID | None = None,
) -> Notification:
    """Create a new in-app notification."""
    notification = Notification(
        utilisateur_id=utilisateur_id,
        type=type,
        titre=titre,
        message=message,
        entite_type=entite_type,
        entite_id=entite_id,
    )
    db.add(notification)
    await db.flush()
    return notification


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------


async def get_notification_by_id(
    db: AsyncSession, notification_id: uuid.UUID
) -> Notification | None:
    """Return a notification by primary key, or None."""
    result = await db.execute(
        select(Notification).where(Notification.id == notification_id)
    )
    return result.scalar_one_or_none()


async def list_notifications(
    db: AsyncSession,
    utilisateur_id: uuid.UUID,
    *,
    limit: int | None = None,
    offset: int | None = None,
) -> list[Notification]:
    """List notifications for a user, optionally paginated."""
    stmt = (
        select(Notification)
        .where(Notification.utilisateur_id == utilisateur_id)
        .order_by(Notification.cree_le.desc())
    )
    if offset is not None:
        stmt = stmt.offset(offset)
    if limit is not None:
        stmt = stmt.limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_unread_notifications(
    db: AsyncSession,
    utilisateur_id: uuid.UUID,
) -> list[Notification]:
    """List notifications that are unread (lue=False) OR not acknowledged (acquittee=False)."""
    stmt = (
        select(Notification)
        .where(
            Notification.utilisateur_id == utilisateur_id,
            or_(
                Notification.lue.is_(False),
                Notification.acquittee.is_(False),
            ),
        )
        .order_by(Notification.cree_le.desc())
    )
    result = await db.execute(stmt)
    return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


async def acknowledge_notification(
    db: AsyncSession,
    notification: Notification,
) -> Notification:
    """Acknowledge a single notification."""
    notification.acquittee = True
    notification.acquittee_le = datetime.now(timezone.utc)
    await db.flush()
    return notification


async def acknowledge_all_notifications(
    db: AsyncSession,
    utilisateur_id: uuid.UUID,
) -> int:
    """Acknowledge all non-acknowledged notifications for a user.

    Returns the number of rows updated.
    """
    now = datetime.now(timezone.utc)
    result = await db.execute(
        update(Notification)
        .where(
            Notification.utilisateur_id == utilisateur_id,
            Notification.acquittee.is_(False),
        )
        .values(acquittee=True, acquittee_le=now)
    )
    await db.flush()
    return result.rowcount  # type: ignore[return-value]


async def mark_as_read(
    db: AsyncSession,
    notification: Notification,
) -> Notification:
    """Mark a notification as read."""
    notification.lue = True
    await db.flush()
    return notification


# ---------------------------------------------------------------------------
# Users (for bulk notification creation)
# ---------------------------------------------------------------------------


async def list_active_users(db: AsyncSession) -> list[Utilisateur]:
    """Return all active, non-locked users."""
    result = await db.execute(
        select(Utilisateur).where(
            Utilisateur.actif.is_(True),
            Utilisateur.verrouille.is_(False),
        )
    )
    return list(result.scalars().all())
