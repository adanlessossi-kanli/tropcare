'use client';

import { useAuth } from '@/lib/auth-context';
import { useRouter } from 'next/navigation';
import { useEffect } from 'react';

export default function TableauDeBordPage() {
  const { utilisateur, isLoading, logout } = useAuth();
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
    <main style={{ padding: '24px', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
      <header style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '24px' }}>
        <h1 style={{ fontSize: '22px', color: '#1a7f5a', margin: 0 }}>TropCare — Tableau de bord</h1>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span style={{ fontSize: '14px', color: '#666' }}>
            {utilisateur.prenom} {utilisateur.nom}
          </span>
          <button
            onClick={() => logout()}
            style={{
              padding: '8px 16px',
              backgroundColor: '#dc2626',
              color: '#fff',
              border: 'none',
              borderRadius: '6px',
              fontSize: '14px',
              cursor: 'pointer',
              minHeight: '48px',
              minWidth: '48px',
            }}
          >
            Déconnexion
          </button>
        </div>
      </header>
      <p style={{ color: '#666' }}>Bienvenue sur TropCare. Le tableau de bord sera disponible prochainement.</p>
    </main>
  );
}
