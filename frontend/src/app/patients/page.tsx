'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import PatientSearch from '@/components/patients/PatientSearch';

export default function PatientsPage() {
  const { utilisateur, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !utilisateur) {
      router.replace('/connexion');
    }
  }, [utilisateur, isLoading, router]);

  if (isLoading || !utilisateur) {
    return (
      <main style={styles.loading}>
        <p>Chargement…</p>
      </main>
    );
  }

  return (
    <main style={styles.main}>
      <header style={styles.header}>
        <h1 style={styles.title}>Patients</h1>
        <div style={styles.headerActions}>
          <button
            onClick={() => router.push('/patients/nouveau')}
            style={styles.btnPrimary}
          >
            + Nouveau patient
          </button>
          <button
            onClick={() => router.push('/tableau-de-bord')}
            style={styles.btnSecondary}
          >
            Tableau de bord
          </button>
        </div>
      </header>

      <PatientSearch onSelect={(id) => router.push(`/patients/${id}`)} />
    </main>
  );
}

const styles: Record<string, React.CSSProperties> = {
  main: {
    padding: '24px',
    fontFamily: 'system-ui, -apple-system, sans-serif',
    maxWidth: '960px',
    margin: '0 auto',
  },
  loading: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: '100vh',
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '24px',
    flexWrap: 'wrap',
    gap: '12px',
  },
  title: {
    fontSize: '22px',
    fontWeight: 700,
    color: '#1a7f5a',
    margin: 0,
  },
  headerActions: {
    display: 'flex',
    gap: '12px',
  },
  btnPrimary: {
    padding: '12px 24px',
    backgroundColor: '#1a7f5a',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '16px',
    fontWeight: 600,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
  btnSecondary: {
    padding: '12px 24px',
    backgroundColor: '#fff',
    color: '#333',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
};
