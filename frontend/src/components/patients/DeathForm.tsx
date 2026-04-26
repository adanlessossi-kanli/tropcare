'use client';

import React, { FormEvent, useState } from 'react';
import { useMutation } from '@apollo/client';
import { ENREGISTRER_DECES } from '@/graphql/patients';

interface DeathFormProps {
  patientId: string;
  onSuccess?: () => void;
  onCancel?: () => void;
}

export default function DeathForm({ patientId, onSuccess, onCancel }: DeathFormProps) {
  const now = new Date();
  const defaultDate = now.toISOString().slice(0, 10);
  const defaultTime = now.toTimeString().slice(0, 5);

  const [dateDeces, setDateDeces] = useState(defaultDate);
  const [heureDeces, setHeureDeces] = useState(defaultTime);
  const [confirmation, setConfirmation] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const [enregistrerDeces, { loading }] = useMutation(ENREGISTRER_DECES);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);

    if (!dateDeces || !heureDeces) {
      setErreur('La date et l\u2019heure du décès sont requises');
      return;
    }
    if (!confirmation) {
      setErreur('Veuillez confirmer l\u2019enregistrement du décès');
      return;
    }

    const dateHeureDeces = `${dateDeces}T${heureDeces}:00`;

    try {
      await enregistrerDeces({
        variables: {
          input: { patientId, dateHeureDeces },
        },
      });
      onSuccess?.();
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : 'Erreur lors de l\u2019enregistrement');
    }
  }

  return (
    <form onSubmit={handleSubmit} style={styles.form}>
      <h3 style={styles.heading}>Enregistrer un décès</h3>

      <div role="alert" style={styles.avertissement}>
        ⚠ Cette action est irréversible. Le dossier patient sera verrouillé en écriture.
      </div>

      {erreur && <div role="alert" style={styles.erreur}>{erreur}</div>}

      <div style={styles.row}>
        <div style={styles.field}>
          <label htmlFor="death-date" style={styles.label}>Date du décès *</label>
          <input
            id="death-date"
            type="date"
            required
            value={dateDeces}
            onChange={(e) => setDateDeces(e.target.value)}
            style={styles.input}
          />
        </div>
        <div style={styles.field}>
          <label htmlFor="death-time" style={styles.label}>Heure du décès *</label>
          <input
            id="death-time"
            type="time"
            required
            value={heureDeces}
            onChange={(e) => setHeureDeces(e.target.value)}
            style={styles.input}
          />
        </div>
      </div>

      <div style={styles.checkboxField}>
        <input
          id="death-confirm"
          type="checkbox"
          checked={confirmation}
          onChange={(e) => setConfirmation(e.target.checked)}
          style={styles.checkbox}
        />
        <label htmlFor="death-confirm" style={styles.checkboxLabel}>
          Je confirme l&apos;enregistrement du décès de ce patient
        </label>
      </div>

      <div style={styles.actions}>
        <button type="submit" disabled={loading || !confirmation} style={styles.btnDanger}>
          {loading ? 'Enregistrement…' : 'Enregistrer le décès'}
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
  heading: { fontSize: '18px', fontWeight: 600, color: '#b91c1c', margin: 0 },
  row: { display: 'flex', gap: '16px', flexWrap: 'wrap' },
  field: { display: 'flex', flexDirection: 'column', gap: '4px', flex: '1 1 180px' },
  label: { fontSize: '14px', fontWeight: 500, color: '#333' },
  input: {
    padding: '12px', border: '1px solid #ccc', borderRadius: '6px',
    fontSize: '16px', minHeight: '48px', boxSizing: 'border-box',
  },
  checkboxField: {
    display: 'flex', alignItems: 'center', gap: '8px',
  },
  checkbox: {
    width: '20px', height: '20px', cursor: 'pointer',
  },
  checkboxLabel: {
    fontSize: '14px', color: '#333',
  },
  avertissement: {
    padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c',
    borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca',
    fontWeight: 500,
  },
  erreur: {
    padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c',
    borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca',
  },
  actions: { display: 'flex', gap: '12px', flexWrap: 'wrap' },
  btnDanger: {
    padding: '12px 24px', backgroundColor: '#b91c1c', color: '#fff',
    border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600,
    cursor: 'pointer', minHeight: '48px', minWidth: '48px',
  },
  btnSecondary: {
    padding: '12px 24px', backgroundColor: '#fff', color: '#333',
    border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px',
    cursor: 'pointer', minHeight: '48px', minWidth: '48px',
  },
};
