'use client';

import React, { useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import { GET_SEUILS_CONFIGURATION, MODIFIER_SEUIL } from '@/graphql/admin';

interface SeuilConfiguration {
  cle: string;
  valeur: number;
  valeurMin: number;
  valeurMax: number;
}

const SEUIL_LABELS: Record<string, string> = {
  seuil_similarite: 'Seuil de similarité',
  seuil_resistance: 'Seuil de résistance',
  seuil_alerte_epidemiologique: "Seuil d'alerte épidémiologique",
};

export default function ThresholdConfiguration() {
  const { data, loading, error, refetch } = useQuery(GET_SEUILS_CONFIGURATION);
  const [modifierSeuil] = useMutation(MODIFIER_SEUIL);
  const [editValues, setEditValues] = useState<Record<string, string>>({});
  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const [actionMsg, setActionMsg] = useState('');

  const seuils: SeuilConfiguration[] = data?.seuilsConfiguration ?? [];

  const getEditValue = (cle: string, valeur: number) =>
    editValues[cle] !== undefined ? editValues[cle] : String(valeur);

  const handleChange = (cle: string, value: string) => {
    setEditValues((prev) => ({ ...prev, [cle]: value }));
    setValidationErrors((prev) => ({ ...prev, [cle]: '' }));
  };

  const handleSave = async (seuil: SeuilConfiguration) => {
    const raw = editValues[seuil.cle];
    if (raw === undefined) return;
    const val = parseFloat(raw);
    if (isNaN(val)) {
      setValidationErrors((prev) => ({ ...prev, [seuil.cle]: 'Valeur numérique requise' }));
      return;
    }
    if (val < seuil.valeurMin || val > seuil.valeurMax) {
      setValidationErrors((prev) => ({
        ...prev,
        [seuil.cle]: `La valeur doit être entre ${seuil.valeurMin} et ${seuil.valeurMax}`,
      }));
      return;
    }
    try {
      await modifierSeuil({ variables: { cle: seuil.cle, valeur: val } });
      setEditValues((prev) => { const n = { ...prev }; delete n[seuil.cle]; return n; });
      refetch();
      setActionMsg('Seuil modifié avec succès');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  return (
    <div style={styles.container}>
      <h3 style={styles.heading}>Configuration des seuils</h3>
      {actionMsg && <div role="status" style={styles.success}>{actionMsg}</div>}
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}
      {loading && <p role="status" style={styles.loading}>Chargement…</p>}

      {!loading && (
        <div style={styles.grid}>
          {seuils.map((s) => (
            <div key={s.cle} style={styles.card}>
              <label htmlFor={`seuil-${s.cle}`} style={styles.cardLabel}>
                {SEUIL_LABELS[s.cle] || s.cle}
              </label>
              <p style={styles.range}>Plage : {s.valeurMin} — {s.valeurMax}</p>
              <div style={styles.inputRow}>
                <input
                  id={`seuil-${s.cle}`}
                  type="number"
                  step="any"
                  min={s.valeurMin}
                  max={s.valeurMax}
                  value={getEditValue(s.cle, s.valeur)}
                  onChange={(e) => handleChange(s.cle, e.target.value)}
                  style={styles.input}
                  inputMode="decimal"
                />
                <button type="button" onClick={() => handleSave(s)} style={styles.btnPrimary}
                  disabled={editValues[s.cle] === undefined}>
                  Enregistrer
                </button>
              </div>
              {validationErrors[s.cle] && (
                <p role="alert" style={styles.validationError}>{validationErrors[s.cle]}</p>
              )}
            </div>
          ))}
          {seuils.length === 0 && <p style={styles.loading}>Aucun seuil configuré.</p>}
        </div>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: { display: 'flex', flexDirection: 'column', gap: '16px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  grid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: '16px' },
  card: { padding: '16px', border: '1px solid #e5e7eb', borderRadius: '8px', backgroundColor: '#fafafa' },
  cardLabel: { fontSize: '15px', fontWeight: 600, color: '#333', display: 'block', marginBottom: '4px' },
  range: { fontSize: '13px', color: '#6b7280', margin: '0 0 8px' },
  inputRow: { display: 'flex', gap: '8px', alignItems: 'center' },
  input: { padding: '12px', border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const, flex: 1 },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  success: { padding: '12px', backgroundColor: '#ecfdf5', color: '#065f46', borderRadius: '6px', fontSize: '14px', border: '1px solid #a7f3d0' },
  erreur: { padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c', borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca' },
  loading: { fontSize: '14px', color: '#9ca3af' },
  validationError: { fontSize: '13px', color: '#dc2626', margin: '4px 0 0' },
};
