'use client';

import { useAuth } from '@/lib/auth-context';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';
import NotificationPanel from '@/components/notifications/NotificationPanel';

export default function NotificationsPage() {
  const { utilisateur, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !utilisateur) {
      router.replace('/connexion');
    }
  }, [utilisateur, isLoading, router]);

  if (isLoading || !utilisateur) {
    return (
      <main style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh' }}>
        <p>Chargement…</p>
      </main>
    );
  }

  return (
    <main style={{ padding: '24px', fontFamily: 'system-ui, -apple-system, sans-serif', maxWidth: '1200px', margin: '0 auto' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
        <h1 style={{ fontSize: '22px', color: '#1a7f5a', margin: 0 }}>TropCare — Notifications</h1>
        <span style={{ fontSize: '14px', color: '#666' }}>
          {utilisateur.prenom} {utilisateur.nom}
        </span>
      </header>
      <NotificationPanel />
    </main>
  );
}
