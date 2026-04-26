'use client';

import React, { FormEvent, useState } from 'react';
import { useMutation } from '@apollo/client';
import { ENREGISTRER_TRANSFERT } from '@/graphql/patients';

interface TransferFormProps {
  patientId: string;
  onSuccess?: () => void;
  onCancel?: () => void;
}

export default function TransferForm({ patientId, onSuccess, onCancel }: TransferFormProps) {
  const [motif, setMotif] = useState('');
  const [etablissement, setEtablissement] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);

  const [enregistrerTransfert, { loading }] = useMutation(ENREGISTRER_TRANSFERT);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    if (!motif.trim()) {
      setErreur('Le motif de transfert est requis');
      return;
    }
    if (!etablissement.trim()) {
      setErreur('L\u2019établissement de destination est requis');
      return;
    }
    try {
      await enregistrerTransfert({
        variables: {
          input: {
            patientId,
            statut: 'TRANSFERE',
            motif: motif.trim(),
            etablissementDestination: etablissement.trim(),
          },
        },
      });
      onSuccess?.();
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : 'Erreur lors de l\u2019enregistrement');
    }
  }

  return (
    <form onSubmit={handleSubmit} style={styles.form}>
      <h3 style={styles.heading}>Enregistrer un transfert</h3>

      {erreur && <div role="alert" style={styles.erreur}>{erreur}</div>}

      <div style={styles.field}>
        <label htmlFor="tf-etablissement" style={styles.label}>
          Établissement de destination *
        </label>
        <input
          id="tf-etablissement"
          type="text"
          required
          value={etablissement}
          onChange={(e) => setEtablissement(e.target.value)}
          style={styles.input}
        />
      </div>

      <div style={styles.field}>
        <label htmlFor="tf-motif" style={styles.label}>Motif du transfert *</label>
        <textarea
          id="tf-motif"
          required
          value={motif}
          onChange={(e) => setMotif(e.target.value)}
          style={{ ...styles.input, minHeight: '80px', resize: 'vertical' as const }}
        />
      </div>

      <div style={styles.actions}>
        <button type="submit" disabled={loading} style={styles.btnPrimary}>
          {loading ? 'Enregistrement…' : 'Enregistrer le transfert'}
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
