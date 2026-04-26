'use client';

import React, { useEffect, useMemo, useState } from 'react';
import { useSubscription } from '@apollo/client';
import { PROGRESSION_PIPELINE } from '@/graphql/pipeline';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

function getWsUrl(): string {
  return API_URL.replace(/^http/, 'ws') + '/graphql';
}

export type EtapePipeline = 'TRIAGE' | 'DIAGNOSTIC' | 'THERAPEUTIQUE' | 'TERMINE' | 'ERREUR';

interface PipelineProgressProps {
  consultationId: string;
  onTermine?: () => void;
  onErreur?: (message: string) => void;
}

const ETAPES_ORDONNEES: { etape: EtapePipeline; label: string }[] = [
  { etape: 'TRIAGE', label: 'Triage' },
  { etape: 'DIAGNOSTIC', label: 'Diagnostic' },
  { etape: 'THERAPEUTIQUE', label: 'Thérapeutique' },
  { etape: 'TERMINE', label: 'Terminé' },
];

function etapeIndex(etape: EtapePipeline): number {
  const idx = ETAPES_ORDONNEES.findIndex((e) => e.etape === etape);
  return idx >= 0 ? idx : -1;
}

export default function PipelineProgress({ consultationId, onTermine, onErreur }: PipelineProgressProps) {
  const [etapeCourante, setEtapeCourante] = useState<EtapePipeline | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [erreurPipeline, setErreurPipeline] = useState<string | null>(null);

  const wsUrl = useMemo(() => getWsUrl(), []);

  const { error: subError } = useSubscription(PROGRESSION_PIPELINE, {
    variables: { consultationId },
    onData: ({ data: subData }) => {
      const progression = subData?.data?.progressionPipeline;
      if (!progression) return;

      const etape = progression.etape as EtapePipeline;
      setEtapeCourante(etape);
      setMessage(progression.message || null);

      if (etape === 'TERMINE') {
        onTermine?.();
      } else if (etape === 'ERREUR') {
        const msg = progression.message || 'Une erreur est survenue dans le pipeline.';
        setErreurPipeline(msg);
        onErreur?.(msg);
      }
    },
  });

  useEffect(() => {
    if (subError) {
      setErreurPipeline(`Erreur de connexion au pipeline : ${subError.message}`);
    }
  }, [subError]);

  const currentIdx = etapeCourante ? etapeIndex(etapeCourante) : -1;

  return (
    <div style={styles.container} role="status" aria-live="polite" aria-label="Progression du pipeline IA">
      <h3 style={styles.heading}>Progression de l'analyse IA</h3>

      {erreurPipeline && (
        <div role="alert" style={styles.erreur}>{erreurPipeline}</div>
      )}

      <div style={styles.stepsContainer}>
        {ETAPES_ORDONNEES.map((step, idx) => {
          let status: 'done' | 'active' | 'pending' = 'pending';
          if (etapeCourante === 'ERREUR') {
            status = idx < currentIdx ? 'done' : 'pending';
          } else if (currentIdx > idx) {
            status = 'done';
          } else if (currentIdx === idx) {
            status = step.etape === 'TERMINE' ? 'done' : 'active';
          }

          return (
            <div key={step.etape} style={styles.step}>
              <div
                style={{
                  ...styles.stepIndicator,
                  ...(status === 'done' ? styles.stepDone : {}),
                  ...(status === 'active' ? styles.stepActive : {}),
                }}
                aria-hidden="true"
              >
                {status === 'done' ? '✓' : idx + 1}
              </div>
              <span
                style={{
                  ...styles.stepLabel,
                  ...(status === 'active' ? styles.stepLabelActive : {}),
                  ...(status === 'done' ? styles.stepLabelDone : {}),
                }}
              >
                {step.label}
              </span>
              {idx < ETAPES_ORDONNEES.length - 1 && (
                <div
                  style={{
                    ...styles.connector,
                    ...(status === 'done' ? styles.connectorDone : {}),
                  }}
                  aria-hidden="true"
                />
              )}
            </div>
          );
        })}
      </div>

      {message && !erreurPipeline && (
        <p style={styles.message}>{message}</p>
      )}

      {!etapeCourante && !erreurPipeline && (
        <p style={styles.waiting}>En attente du démarrage du pipeline…</p>
      )}
    </div>
  );
}

// Expose wsUrl getter for testing
PipelineProgress.getWsUrl = getWsUrl;

const styles: Record<string, React.CSSProperties> = {
  container: {
    padding: '20px',
    backgroundColor: '#f9fafb',
    borderRadius: '8px',
    border: '1px solid #e5e7eb',
  },
  heading: {
    fontSize: '16px',
    fontWeight: 600,
    color: '#333',
    margin: '0 0 16px',
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
    marginBottom: '12px',
  },
  stepsContainer: {
    display: 'flex',
    alignItems: 'center',
    gap: '0',
    flexWrap: 'wrap' as const,
  },
  step: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    position: 'relative' as const,
  },
  stepIndicator: {
    width: '36px',
    height: '36px',
    borderRadius: '50%',
    display: 'flex',
    alignItems: 'center',
    justifyContent: 'center',
    fontSize: '14px',
    fontWeight: 600,
    backgroundColor: '#e5e7eb',
    color: '#6b7280',
    flexShrink: 0,
  },
  stepDone: {
    backgroundColor: '#1a7f5a',
    color: '#fff',
  },
  stepActive: {
    backgroundColor: '#fff',
    color: '#1a7f5a',
    border: '2px solid #1a7f5a',
    animation: 'pulse 1.5s ease-in-out infinite',
  },
  stepLabel: {
    fontSize: '14px',
    color: '#6b7280',
    whiteSpace: 'nowrap' as const,
  },
  stepLabelActive: {
    color: '#1a7f5a',
    fontWeight: 600,
  },
  stepLabelDone: {
    color: '#065f46',
  },
  connector: {
    width: '32px',
    height: '2px',
    backgroundColor: '#e5e7eb',
    margin: '0 8px',
    flexShrink: 0,
  },
  connectorDone: {
    backgroundColor: '#1a7f5a',
  },
  message: {
    marginTop: '12px',
    fontSize: '14px',
    color: '#555',
    fontStyle: 'italic' as const,
  },
  waiting: {
    marginTop: '12px',
    fontSize: '14px',
    color: '#9ca3af',
  },
};
