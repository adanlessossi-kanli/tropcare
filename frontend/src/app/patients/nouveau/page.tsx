'use client';

import React, { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import PatientForm from '@/components/patients/PatientForm';

export default function NouveauPatientPage() {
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
        <button
          onClick={() => router.push('/patients')}
          style={styles.backBtn}
          aria-label="Retour à la liste des patients"
        >
          ← Retour
        </button>
      </header>

      <PatientForm
        onSuccess={(patient) => {
          router.push(`/patients/${patient.id}`);
        }}
      />
    </main>
  );
}

const styles: Record<string, React.CSSProperties> = {
  main: {
    padding: '24px',
    fontFamily: 'system-ui, -apple-system, sans-serif',
    maxWidth: '720px',
    margin: '0 auto',
  },
  loading: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: '100vh',
  },
  header: {
    marginBottom: '16px',
  },
  backBtn: {
    padding: '10px 16px',
    backgroundColor: 'transparent',
    color: '#1a7f5a',
    border: 'none',
    fontSize: '16px',
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
};
