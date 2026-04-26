'use client';

import React, { useCallback, useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { useLazyQuery, useQuery } from '@apollo/client';
import { useAuth } from '@/lib/auth-context';
import { GET_PATIENT } from '@/graphql/patients';
import { GET_RECOMMANDATION_PAR_CONSULTATION } from '@/graphql/pipeline';
import ConsultationPanel from '@/components/pipeline/ConsultationPanel';
import PipelineProgress from '@/components/pipeline/PipelineProgress';
import RecommendationView from '@/components/pipeline/RecommendationView';

type Phase = 'saisie' | 'pipeline' | 'resultat';

export default function ConsultationPage() {
  const params = useParams();
  const patientId = params.id as string;
  const router = useRouter();
  const { utilisateur, isLoading: authLoading } = useAuth();

  const [phase, setPhase] = useState<Phase>('saisie');
  const [consultationId, setConsultationId] = useState<string | null>(null);

  const { data: patientData, loading: patientLoading } = useQuery(GET_PATIENT, {
    variables: { id: patientId },
    skip: !patientId || authLoading || !utilisateur,
  });

  const [fetchRecommandation, { data: recoData }] = useLazyQuery(
    GET_RECOMMANDATION_PAR_CONSULTATION,
    { fetchPolicy: 'network-only' },
  );

  useEffect(() => {
    if (!authLoading && !utilisateur) {
      router.replace('/connexion');
    }
  }, [utilisateur, authLoading, router]);

  const handleConsultationLancee = useCallback((id: string) => {
    setConsultationId(id);
    setPhase('pipeline');
  }, []);

  const handlePipelineTermine = useCallback(() => {
    if (consultationId) {
      fetchRecommandation({ variables: { consultationId } });
    }
    setPhase('resultat');
  }, [consultationId, fetchRecommandation]);

  const handlePipelineErreur = useCallback(() => {
    // Stay on pipeline phase — error is displayed in PipelineProgress
  }, []);

  const handleActionComplete = useCallback(() => {
    if (consultationId) {
      fetchRecommandation({ variables: { consultationId } });
    }
  }, [consultationId, fetchRecommandation]);

  if (authLoading || patientLoading || !utilisateur) {
    return (
      <main style={styles.loading}>
        <p>Chargement…</p>
      </main>
    );
  }

  const patient = patientData?.patient;

  return (
    <main style={styles.main}>
      <header style={styles.header}>
        <button
          onClick={() => router.push(`/patients/${patientId}`)}
          style={styles.backBtn}
          aria-label="Retour au dossier patient"
        >
          ← Retour au dossier
        </button>
        {patient && (
          <h1 style={styles.title}>
            Consultation — {patient.prenom} {patient.nom}
          </h1>
        )}
      </header>

      {phase === 'saisie' && (
        <ConsultationPanel
          patientId={patientId}
          onConsultationLancee={handleConsultationLancee}
        />
      )}

      {phase === 'pipeline' && consultationId && (
        <PipelineProgress
          consultationId={consultationId}
          onTermine={handlePipelineTermine}
          onErreur={handlePipelineErreur}
        />
      )}

      {phase === 'resultat' && recoData?.recommandationParConsultation && (
        <RecommendationView
          recommandation={recoData.recommandationParConsultation}
          onActionComplete={handleActionComplete}
        />
      )}

      {phase === 'resultat' && !recoData?.recommandationParConsultation && (
        <div style={styles.loadingResult}>
          <p>Chargement de la recommandation…</p>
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
    marginBottom: '24px',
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
    marginBottom: '8px',
  },
  title: {
    fontSize: '22px',
    fontWeight: 600,
    color: '#333',
    margin: 0,
  },
  loadingResult: {
    padding: '24px',
    textAlign: 'center' as const,
    color: '#6b7280',
  },
};
