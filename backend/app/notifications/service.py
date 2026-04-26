"""Notification service — business logic layer.

Follows the same pattern as EpidemiologyService: methods receive AsyncSession,
use db.flush() not db.commit(), raise custom errors.
"""

import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AlerteEpidemio, Notification
from app.notifications import repository as repo

# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

NOTIF_001_NOT_FOUND = "NOTIF_001"
NOTIF_002_WRONG_USER = "NOTIF_002"


class NotificationError(Exception):
    """Raised when a notification operation fails."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------


class NotificationService:
    """Business logic for in-app notifications.

    Every public method receives an ``AsyncSession`` so the caller controls
    the database transaction boundary.
    """

    # ------------------------------------------------------------------
    # Create
    # ------------------------------------------------------------------

    async def create_notification(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
        type: str,
        titre: str,
        message: str,
        entite_type: str | None = None,
        entite_id: uuid.UUID | None = None,
    ) -> Notification:
        """Create an in-app notification for a specific user."""
        return await repo.create_notification(
            db,
            utilisateur_id=utilisateur_id,
            type=type,
            titre=titre,
            message=message,
            entite_type=entite_type,
            entite_id=entite_id,
        )

    async def create_alert_notifications(
        self,
        db: AsyncSession,
        *,
        alerte: AlerteEpidemio,
    ) -> list[Notification]:
        """Create notifications for all active users when an epidemiological
        alert is triggered.

        Returns the list of created notifications.
        """
        users = await repo.list_active_users(db)
        notifications: list[Notification] = []
        for user in users:
            notif = await repo.create_notification(
                db,
                utilisateur_id=user.id,
                type="alerte_epidemio",
                titre=f"Alerte épidémiologique — {alerte.periode}",
                message=(
                    f"{alerte.nombre_cas} cas enregistrés pour la période "
                    f"{alerte.periode}. Seuil d'alerte atteint."
                ),
                entite_type="alerte_epidemio",
                entite_id=alerte.id,
            )
            notifications.append(notif)
        return notifications

    # ------------------------------------------------------------------
    # Read
    # ------------------------------------------------------------------

    async def get_notifications(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
        limit: int | None = None,
        offset: int | None = None,
    ) -> list[Notification]:
        """List notifications for a user, optionally paginated."""
        return await repo.list_notifications(
            db, utilisateur_id, limit=limit, offset=offset
        )

    async def get_unread_notifications(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
    ) -> list[Notification]:
        """List unread notifications for a user.

        Returns notifications where lue=False OR acquittee=False.
        """
        return await repo.list_unread_notifications(db, utilisateur_id)

    # ------------------------------------------------------------------
    # Acknowledge / Read
    # ------------------------------------------------------------------

    async def acknowledge_notification(
        self,
        db: AsyncSession,
        *,
        notification_id: uuid.UUID,
        utilisateur_id: uuid.UUID,
    ) -> Notification:
        """Acknowledge a single notification (acquittee=True, acquittee_le=now).

        Raises NotificationError if the notification does not exist or
        belongs to a different user.
        """
        notification = await repo.get_notification_by_id(db, notification_id)
        if notification is None:
            raise NotificationError(
                NOTIF_001_NOT_FOUND,
                "Notification introuvable",
            )
        if notification.utilisateur_id != utilisateur_id:
            raise NotificationError(
                NOTIF_002_WRONG_USER,
                "Cette notification appartient à un autre utilisateur",
            )
        return await repo.acknowledge_notification(db, notification)

    async def acknowledge_all_notifications(
        self,
        db: AsyncSession,
        *,
        utilisateur_id: uuid.UUID,
    ) -> int:
        """Acknowledge all unread notifications for a user.

        Returns the number of notifications acknowledged.
        """
        return await repo.acknowledge_all_notifications(db, utilisateur_id)

    async def mark_as_read(
        self,
        db: AsyncSession,
        *,
        notification_id: uuid.UUID,
        utilisateur_id: uuid.UUID,
    ) -> Notification:
        """Mark a notification as read (lue=True).

        Raises NotificationError if the notification does not exist or
        belongs to a different user.
        """
        notification = await repo.get_notification_by_id(db, notification_id)
        if notification is None:
            raise NotificationError(
                NOTIF_001_NOT_FOUND,
                "Notification introuvable",
            )
        if notification.utilisateur_id != utilisateur_id:
            raise NotificationError(
                NOTIF_002_WRONG_USER,
                "Cette notification appartient à un autre utilisateur",
            )
        return await repo.mark_as_read(db, notification)
