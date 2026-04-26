'use client';

import React, { FormEvent, useCallback, useState } from 'react';
import { useMutation } from '@apollo/client';
import { SOUMETTRE_CONSULTATION } from '@/graphql/pipeline';

interface ConsultationPanelProps {
  patientId: string;
  onConsultationLancee?: (consultationId: string) => void;
}

interface SignesVitaux {
  temperature: string;
  tensionSystolique: string;
  tensionDiastolique: string;
  frequenceCardiaque: string;
  frequenceRespiratoire: string;
  saturationO2: string;
}

const INITIAL_SIGNES: SignesVitaux = {
  temperature: '',
  tensionSystolique: '',
  tensionDiastolique: '',
  frequenceCardiaque: '',
  frequenceRespiratoire: '',
  saturationO2: '',
};

export default function ConsultationPanel({ patientId, onConsultationLancee }: ConsultationPanelProps) {
  const [symptomes, setSymptomes] = useState<string[]>([]);
  const [symptomeInput, setSymptomeInput] = useState('');
  const [signesVitaux, setSignesVitaux] = useState<SignesVitaux>(INITIAL_SIGNES);
  const [antecedents, setAntecedents] = useState<string[]>([]);
  const [antecedentInput, setAntecedentInput] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);

  const [soumettreConsultation, { loading }] = useMutation(SOUMETTRE_CONSULTATION);

  const ajouterSymptome = useCallback(() => {
    const val = symptomeInput.trim();
    if (val && !symptomes.includes(val)) {
      setSymptomes((prev) => [...prev, val]);
      setSymptomeInput('');
    }
  }, [symptomeInput, symptomes]);

  const supprimerSymptome = (index: number) => {
    setSymptomes((prev) => prev.filter((_, i) => i !== index));
  };

  const ajouterAntecedent = useCallback(() => {
    const val = antecedentInput.trim();
    if (val && !antecedents.includes(val)) {
      setAntecedents((prev) => [...prev, val]);
      setAntecedentInput('');
    }
  }, [antecedentInput, antecedents]);

  const supprimerAntecedent = (index: number) => {
    setAntecedents((prev) => prev.filter((_, i) => i !== index));
  };

  const handleSigneChange = (champ: keyof SignesVitaux, valeur: string) => {
    setSignesVitaux((prev) => ({ ...prev, [champ]: valeur }));
  };

  const buildSignesVitauxJSON = (): Record<string, number> => {
    const result: Record<string, number> = {};
    for (const [key, val] of Object.entries(signesVitaux)) {
      const num = parseFloat(val);
      if (!isNaN(num)) {
        result[key] = num;
      }
    }
    return result;
  };

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);

    if (symptomes.length === 0) {
      setErreur('Veuillez saisir au moins un symptôme.');
      return;
    }

    try {
      const { data } = await soumettreConsultation({
        variables: {
          input: {
            patientId,
            symptomes,
            signesVitaux: buildSignesVitauxJSON(),
            antecedents: antecedents.length > 0 ? antecedents : undefined,
          },
        },
      });
      if (data?.soumettreConsultation?.consultationId) {
        onConsultationLancee?.(data.soumettreConsultation.consultationId);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Erreur lors de la soumission de la consultation';
      setErreur(message);
    }
  }

  return (
    <form onSubmit={handleSubmit} style={styles.form} noValidate>
      <h2 style={styles.heading}>Nouvelle consultation</h2>

      {erreur && (
        <div role="alert" style={styles.erreur}>{erreur}</div>
      )}

      {/* Symptômes */}
      <fieldset style={styles.fieldset}>
        <legend style={styles.legend}>Symptômes *</legend>
        <div style={styles.tagInputRow}>
          <input
            id="cp-symptome"
            type="text"
            value={symptomeInput}
            onChange={(e) => setSymptomeInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                ajouterSymptome();
              }
            }}
            placeholder="Saisir un symptôme puis Entrée"
            style={styles.input}
            aria-label="Saisir un symptôme"
          />
          <button
            type="button"
            onClick={ajouterSymptome}
            style={styles.btnAdd}
            aria-label="Ajouter le symptôme"
          >
            Ajouter
          </button>
        </div>
        {symptomes.length > 0 && (
          <div style={styles.tagList} role="list" aria-label="Symptômes ajoutés">
            {symptomes.map((s, i) => (
              <span key={i} style={styles.tag} role="listitem">
                {s}
                <button
                  type="button"
                  onClick={() => supprimerSymptome(i)}
                  style={styles.tagRemove}
                  aria-label={`Supprimer ${s}`}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </fieldset>

      {/* Signes vitaux */}
      <fieldset style={styles.fieldset}>
        <legend style={styles.legend}>Signes vitaux</legend>
        <div style={styles.gridSignes}>
          <div style={styles.field}>
            <label htmlFor="cp-temp" style={styles.label}>Température (°C)</label>
            <input id="cp-temp" type="number" inputMode="decimal" step="0.1" value={signesVitaux.temperature} onChange={(e) => handleSigneChange('temperature', e.target.value)} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="cp-tas" style={styles.label}>Tension systolique (mmHg)</label>
            <input id="cp-tas" type="number" inputMode="numeric" value={signesVitaux.tensionSystolique} onChange={(e) => handleSigneChange('tensionSystolique', e.target.value)} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="cp-tad" style={styles.label}>Tension diastolique (mmHg)</label>
            <input id="cp-tad" type="number" inputMode="numeric" value={signesVitaux.tensionDiastolique} onChange={(e) => handleSigneChange('tensionDiastolique', e.target.value)} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="cp-fc" style={styles.label}>Fréquence cardiaque (bpm)</label>
            <input id="cp-fc" type="number" inputMode="numeric" value={signesVitaux.frequenceCardiaque} onChange={(e) => handleSigneChange('frequenceCardiaque', e.target.value)} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="cp-fr" style={styles.label}>Fréquence respiratoire (/min)</label>
            <input id="cp-fr" type="number" inputMode="numeric" value={signesVitaux.frequenceRespiratoire} onChange={(e) => handleSigneChange('frequenceRespiratoire', e.target.value)} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="cp-spo2" style={styles.label}>Saturation O₂ (%)</label>
            <input id="cp-spo2" type="number" inputMode="numeric" value={signesVitaux.saturationO2} onChange={(e) => handleSigneChange('saturationO2', e.target.value)} style={styles.input} />
          </div>
        </div>
      </fieldset>

      {/* Antécédents */}
      <fieldset style={styles.fieldset}>
        <legend style={styles.legend}>Antécédents médicaux</legend>
        <div style={styles.tagInputRow}>
          <input
            id="cp-antecedent"
            type="text"
            value={antecedentInput}
            onChange={(e) => setAntecedentInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                ajouterAntecedent();
              }
            }}
            placeholder="Saisir un antécédent puis Entrée"
            style={styles.input}
            aria-label="Saisir un antécédent"
          />
          <button
            type="button"
            onClick={ajouterAntecedent}
            style={styles.btnAdd}
            aria-label="Ajouter l'antécédent"
          >
            Ajouter
          </button>
        </div>
        {antecedents.length > 0 && (
          <div style={styles.tagList} role="list" aria-label="Antécédents ajoutés">
            {antecedents.map((a, i) => (
              <span key={i} style={styles.tag} role="listitem">
                {a}
                <button
                  type="button"
                  onClick={() => supprimerAntecedent(i)}
                  style={styles.tagRemove}
                  aria-label={`Supprimer ${a}`}
                >
                  ×
                </button>
              </span>
            ))}
          </div>
        )}
      </fieldset>

      <button type="submit" disabled={loading} style={styles.btnPrimary}>
        {loading ? 'Lancement du pipeline…' : 'Lancer la consultation IA'}
      </button>
    </form>
  );
}

const styles: Record<string, React.CSSProperties> = {
  form: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
    maxWidth: '720px',
  },
  heading: {
    fontSize: '20px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: 0,
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
  fieldset: {
    border: '1px solid #e5e7eb',
    borderRadius: '8px',
    padding: '16px',
    margin: 0,
  },
  legend: {
    fontSize: '15px',
    fontWeight: 600,
    color: '#333',
    padding: '0 8px',
  },
  field: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
  },
  label: {
    fontSize: '13px',
    fontWeight: 500,
    color: '#555',
  },
  input: {
    padding: '12px',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    minHeight: '48px',
    boxSizing: 'border-box' as const,
    flex: 1,
  },
  tagInputRow: {
    display: 'flex',
    gap: '8px',
    alignItems: 'stretch',
  },
  tagList: {
    display: 'flex',
    flexWrap: 'wrap' as const,
    gap: '8px',
    marginTop: '10px',
  },
  tag: {
    display: 'inline-flex',
    alignItems: 'center',
    gap: '6px',
    padding: '6px 12px',
    backgroundColor: '#ecfdf5',
    color: '#065f46',
    borderRadius: '16px',
    fontSize: '14px',
    border: '1px solid #a7f3d0',
  },
  tagRemove: {
    background: 'none',
    border: 'none',
    color: '#065f46',
    fontSize: '18px',
    cursor: 'pointer',
    padding: '0 2px',
    lineHeight: 1,
    minWidth: '24px',
    minHeight: '24px',
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
  },
  gridSignes: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))',
    gap: '12px',
    marginTop: '8px',
  },
  btnAdd: {
    padding: '12px 16px',
    backgroundColor: '#f3f4f6',
    color: '#333',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
    whiteSpace: 'nowrap' as const,
  },
  btnPrimary: {
    padding: '14px 28px',
    backgroundColor: '#1a7f5a',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '16px',
    fontWeight: 600,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
    alignSelf: 'flex-start',
  },
};
