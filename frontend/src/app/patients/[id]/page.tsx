'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useQuery } from '@apollo/client';
import { useAuth } from '@/lib/auth-context';
import { GET_PATIENT } from '@/graphql/patients';
import PatientRecord from '@/components/patients/PatientRecord';
import DischargeForm from '@/components/patients/DischargeForm';
import TransferForm from '@/components/patients/TransferForm';
import DeathForm from '@/components/patients/DeathForm';

type ActionForm = 'sortie' | 'transfert' | 'deces' | null;

export default function PatientDetailPage() {
  const params = useParams();
  const patientId = params.id as string;
  const router = useRouter();
  const { utilisateur, isLoading: authLoading } = useAuth();
  const [activeForm, setActiveForm] = useState<ActionForm>(null);

  const { data, loading, error, refetch } = useQuery(GET_PATIENT, {
    variables: { id: patientId },
    skip: !patientId || authLoading || !utilisateur,
  });

  useEffect(() => {
    if (!authLoading && !utilisateur) {
      router.replace('/connexion');
    }
  }, [utilisateur, authLoading, router]);

  if (authLoading || loading || !utilisateur) {
    return (
      <main style={styles.loading}>
        <p>Chargement…</p>
      </main>
    );
  }

  if (error) {
    return (
      <main style={styles.main}>
        <div role="alert" style={styles.erreur}>
          Erreur lors du chargement du dossier patient : {error.message}
        </div>
        <button onClick={() => router.push('/patients')} style={styles.backBtn}>
          ← Retour à la liste
        </button>
      </main>
    );
  }

  const patient = data?.patient;
  if (!patient) {
    return (
      <main style={styles.main}>
        <p>Patient introuvable.</p>
        <button onClick={() => router.push('/patients')} style={styles.backBtn}>
          ← Retour à la liste
        </button>
      </main>
    );
  }

  const isTerminal = ['SORTI_GUERISON', 'SORTI_CONTRE_AVIS', 'TRANSFERE', 'DECEDE'].includes(
    patient.statutPriseEnCharge
  );
  const canRecordDeath = utilisateur.role !== 'infirmier';

  function handleActionSuccess() {
    setActiveForm(null);
    refetch();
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

        {!isTerminal && patient.statutPriseEnCharge === 'EN_TRAITEMENT' && (
          <div style={styles.actions}>
            <button
              onClick={() => setActiveForm('sortie')}
              style={styles.btnAction}
            >
              Sortie
            </button>
            <button
              onClick={() => setActiveForm('transfert')}
              style={styles.btnAction}
            >
              Transfert
            </button>
            {canRecordDeath && (
              <button
                onClick={() => setActiveForm('deces')}
                style={styles.btnDanger}
              >
                Décès
              </button>
            )}
          </div>
        )}
      </header>

      <PatientRecord patient={patient} />

      {activeForm === 'sortie' && (
        <div style={styles.formOverlay}>
          <DischargeForm
            patientId={patientId}
            onSuccess={handleActionSuccess}
            onCancel={() => setActiveForm(null)}
          />
        </div>
      )}
      {activeForm === 'transfert' && (
        <div style={styles.formOverlay}>
          <TransferForm
            patientId={patientId}
            onSuccess={handleActionSuccess}
            onCancel={() => setActiveForm(null)}
          />
        </div>
      )}
      {activeForm === 'deces' && (
        <div style={styles.formOverlay}>
          <DeathForm
            patientId={patientId}
            onSuccess={handleActionSuccess}
            onCancel={() => setActiveForm(null)}
          />
        </div>
      )}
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
    marginBottom: '16px',
    flexWrap: 'wrap',
    gap: '12px',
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
  actions: {
    display: 'flex',
    gap: '12px',
    flexWrap: 'wrap',
  },
  btnAction: {
    padding: '10px 20px',
    backgroundColor: '#fff',
    color: '#1a7f5a',
    border: '1px solid #1a7f5a',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
  btnDanger: {
    padding: '10px 20px',
    backgroundColor: '#fff',
    color: '#b91c1c',
    border: '1px solid #b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
    marginBottom: '16px',
  },
  formOverlay: {
    marginTop: '24px',
    padding: '24px',
    backgroundColor: '#f9fafb',
    borderRadius: '8px',
    border: '1px solid #e5e7eb',
  },
};
