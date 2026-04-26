'use client';

import React, { FormEvent, useState } from 'react';
import { useMutation } from '@apollo/client';
import { ENREGISTRER_SORTIE } from '@/graphql/patients';

interface DischargeFormProps {
  patientId: string;
  onSuccess?: () => void;
  onCancel?: () => void;
}

export default function DischargeForm({ patientId, onSuccess, onCancel }: DischargeFormProps) {
  const [statut, setStatut] = useState<'SORTI_GUERISON' | 'SORTI_CONTRE_AVIS'>('SORTI_GUERISON');
  const [motif, setMotif] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);

  const [enregistrerSortie, { loading }] = useMutation(ENREGISTRER_SORTIE);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    if (!motif.trim()) {
      setErreur('Le motif de sortie est requis');
      return;
    }
    try {
      await enregistrerSortie({
        variables: {
          input: { patientId, statut, motif: motif.trim() },
        },
      });
      onSuccess?.();
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : 'Erreur lors de l\u2019enregistrement');
    }
  }

  return (
    <form onSubmit={handleSubmit} style={styles.form}>
      <h3 style={styles.heading}>Enregistrer la sortie du patient</h3>

      {erreur && <div role="alert" style={styles.erreur}>{erreur}</div>}

      <div style={styles.field}>
        <label htmlFor="df-statut" style={styles.label}>Type de sortie *</label>
        <select
          id="df-statut"
          value={statut}
          onChange={(e) => setStatut(e.target.value as 'SORTI_GUERISON' | 'SORTI_CONTRE_AVIS')}
          style={styles.input}
        >
          <option value="SORTI_GUERISON">Sortie guérison</option>
          <option value="SORTI_CONTRE_AVIS">Sortie contre avis médical</option>
        </select>
      </div>

      <div style={styles.field}>
        <label htmlFor="df-motif" style={styles.label}>Motif *</label>
        <textarea
          id="df-motif"
          required
          value={motif}
          onChange={(e) => setMotif(e.target.value)}
          style={{ ...styles.input, minHeight: '80px', resize: 'vertical' as const }}
        />
      </div>

      <div style={styles.actions}>
        <button type="submit" disabled={loading} style={styles.btnPrimary}>
          {loading ? 'Enregistrement…' : 'Enregistrer la sortie'}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} style={styles.btnSecondary}>
            Annuler
          </button>
        )}
      </div>
    </form>
  );
}

const styles: Record<string, React.CSSProperties> = {
  form: { display: 'flex', flexDirection: 'column', gap: '16px', maxWidth: '480px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  field: { display: 'flex', flexDirection: 'column', gap: '4px' },
  label: { fontSize: '14px', fontWeight: 500, color: '#333' },
  input: {
    padding: '12px', border: '1px solid #ccc', borderRadius: '6px',
    fontSize: '16px', minHeight: '48px', boxSizing: 'border-box',
  },
  erreur: {
    padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c',
    borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca',
  },
  actions: { display: 'flex', gap: '12px', flexWrap: 'wrap' },
  btnPrimary: {
    padding: '12px 24px', backgroundColor: '#1a7f5a', color: '#fff',
    border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600,
    cursor: 'pointer', minHeight: '48px', minWidth: '48px',
  },
  btnSecondary: {
    padding: '12px 24px', backgroundColor: '#fff', color: '#333',
    border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px',
    cursor: 'pointer', minHeight: '48px', minWidth: '48px',
  },
};
