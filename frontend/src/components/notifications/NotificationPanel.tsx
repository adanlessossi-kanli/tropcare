'use client';

import React, { useCallback } from 'react';
import { useMutation, useQuery, useSubscription } from '@apollo/client';
import {
  NOTIFICATIONS,
  ACQUITTER_NOTIFICATION,
  ACQUITTER_TOUTES_NOTIFICATIONS,
  NOUVELLE_NOTIFICATION_SUBSCRIPTION,
} from '@/graphql/epidemiology';

export interface Notification {
  id: string;
  type: string;
  titre: string;
  message: string;
  lue: boolean;
  acquittee: boolean;
  entiteType: string | null;
  entiteId: string | null;
  creeLe: string;
  acquitteeLe: string | null;
}

function formatDateTime(iso: string): string {
  try {
    const d = new Date(iso);
    return d.toLocaleDateString('fr-FR', {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    });
  } catch {
    return iso;
  }
}

export default function NotificationPanel() {
  const { data, loading, error, refetch } = useQuery(NOTIFICATIONS, {
    variables: { first: 50 },
  });

  const [acquitterNotification, { loading: acquittantUne }] = useMutation(ACQUITTER_NOTIFICATION);
  const [acquitterToutes, { loading: acquittantToutes }] = useMutation(ACQUITTER_TOUTES_NOTIFICATIONS);

  // Real-time subscription for new notifications
  useSubscription(NOUVELLE_NOTIFICATION_SUBSCRIPTION, {
    onData: () => {
      refetch();
    },
  });

  const notifications: Notification[] = data?.notifications ?? [];
  const nonAcquittees = notifications.filter((n) => !n.acquittee);

  const handleAcquitter = useCallback(
    async (id: string) => {
      try {
        await acquitterNotification({ variables: { id } });
        refetch();
      } catch {
        // Silently handle — user can retry
      }
    },
    [acquitterNotification, refetch],
  );

  const handleAcquitterToutes = useCallback(async () => {
    try {
      await acquitterToutes();
      refetch();
    } catch {
      // Silently handle — user can retry
    }
  }, [acquitterToutes, refetch]);

  return (
    <div style={styles.container}>
      <div style={styles.headerRow}>
        <h2 style={styles.heading}>Notifications</h2>
        {nonAcquittees.length > 0 && (
          <button
            type="button"
            onClick={handleAcquitterToutes}
            disabled={acquittantToutes}
            style={styles.btnAcquitterToutes}
            aria-label="Acquitter toutes les notifications"
          >
            {acquittantToutes ? 'Acquittement…' : 'Tout acquitter'}
          </button>
        )}
      </div>

      {nonAcquittees.length > 0 && (
        <div style={styles.badge} aria-live="polite">
          {nonAcquittees.length} notification{nonAcquittees.length > 1 ? 's' : ''} non acquittée{nonAcquittees.length > 1 ? 's' : ''}
        </div>
      )}

      {error && (
        <div role="alert" style={styles.erreur}>
          Erreur lors du chargement des notifications : {error.message}
        </div>
      )}

      {loading && (
        <p style={styles.loading} role="status">Chargement des notifications…</p>
      )}

      {!loading && !error && notifications.length === 0 && (
        <p style={styles.empty}>Aucune notification.</p>
      )}

      {!loading && !error && notifications.length > 0 && (
        <ul style={styles.list} role="list" aria-label="Liste des notifications">
          {notifications.map((notif) => (
            <li
              key={notif.id}
              style={{
                ...styles.item,
                ...(notif.acquittee ? styles.itemAcquittee : styles.itemNonAcquittee),
              }}
              role="listitem"
            >
              <div style={styles.itemHeader}>
                <span style={styles.itemTitre}>{notif.titre}</span>
                <span style={styles.itemDate}>{formatDateTime(notif.creeLe)}</span>
              </div>
              <p style={styles.itemMessage}>{notif.message}</p>
              <div style={styles.itemFooter}>
                <span style={styles.itemType}>{notif.type}</span>
                {notif.acquittee ? (
                  <span style={styles.acquitteeLabel}>
                    Acquittée {notif.acquitteeLe ? `le ${formatDateTime(notif.acquitteeLe)}` : ''}
                  </span>
                ) : (
                  <button
                    type="button"
                    onClick={() => handleAcquitter(notif.id)}
                    disabled={acquittantUne}
                    style={styles.btnAcquitter}
                    aria-label={`Acquitter la notification : ${notif.titre}`}
                  >
                    Acquitter
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
  },
  headerRow: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap' as const,
    gap: '12px',
  },
  heading: {
    fontSize: '20px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: 0,
  },
  badge: {
    display: 'inline-block',
    padding: '6px 12px',
    backgroundColor: '#fef3c7',
    color: '#92400e',
    borderRadius: '16px',
    fontSize: '13px',
    fontWeight: 600,
    border: '1px solid #fde68a',
    alignSelf: 'flex-start',
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
  loading: {
    fontSize: '14px',
    color: '#9ca3af',
  },
  empty: {
    fontSize: '14px',
    color: '#9ca3af',
    fontStyle: 'italic' as const,
  },
  list: {
    listStyle: 'none',
    margin: 0,
    padding: 0,
    display: 'flex',
    flexDirection: 'column',
    gap: '10px',
  },
  item: {
    padding: '16px',
    borderRadius: '8px',
    border: '1px solid #e5e7eb',
  },
  itemNonAcquittee: {
    backgroundColor: '#fffbeb',
    borderColor: '#fde68a',
  },
  itemAcquittee: {
    backgroundColor: '#f9fafb',
    borderColor: '#e5e7eb',
    opacity: 0.8,
  },
  itemHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
    gap: '8px',
    marginBottom: '6px',
  },
  itemTitre: {
    fontSize: '15px',
    fontWeight: 600,
    color: '#333',
  },
  itemDate: {
    fontSize: '12px',
    color: '#9ca3af',
    whiteSpace: 'nowrap' as const,
  },
  itemMessage: {
    fontSize: '14px',
    color: '#555',
    margin: '0 0 10px',
    lineHeight: '1.5',
  },
  itemFooter: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    gap: '8px',
  },
  itemType: {
    fontSize: '12px',
    color: '#6b7280',
    textTransform: 'uppercase' as const,
    letterSpacing: '0.5px',
  },
  acquitteeLabel: {
    fontSize: '12px',
    color: '#065f46',
    fontStyle: 'italic' as const,
  },
  btnAcquitter: {
    padding: '10px 16px',
    backgroundColor: '#1a7f5a',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
  btnAcquitterToutes: {
    padding: '10px 20px',
    backgroundColor: '#f59e0b',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 600,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
};
