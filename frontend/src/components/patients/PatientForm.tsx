'use client';

import React, { FormEvent, useCallback, useState } from 'react';
import { useLazyQuery, useMutation } from '@apollo/client';
import { CREER_PATIENT, DOUBLONS_POTENTIELS } from '@/graphql/patients';

interface PatientFormProps {
  onSuccess?: (patient: { id: string }) => void;
}

interface FormData {
  nom: string;
  prenom: string;
  dateNaissance: string;
  sexe: string;
  telephone: string;
  adresse: string;
  motifConsultation: string;
}

const INITIAL_FORM: FormData = {
  nom: '',
  prenom: '',
  dateNaissance: '',
  sexe: '',
  telephone: '',
  adresse: '',
  motifConsultation: '',
};

interface Doublon {
  id: string;
  nom: string;
  prenom: string;
  dateNaissance: string;
  telephone?: string;
}

export default function PatientForm({ onSuccess }: PatientFormProps) {
  const [form, setForm] = useState<FormData>(INITIAL_FORM);
  const [erreurs, setErreurs] = useState<Partial<Record<keyof FormData, string>>>({});
  const [doublons, setDoublons] = useState<Doublon[]>([]);
  const [confirmationDoublons, setConfirmationDoublons] = useState(false);
  const [erreurServeur, setErreurServeur] = useState<string | null>(null);

  const [verifierDoublons, { loading: verifEnCours }] = useLazyQuery(DOUBLONS_POTENTIELS, {
    fetchPolicy: 'network-only',
  });
  const [creerPatient, { loading: creationEnCours }] = useMutation(CREER_PATIENT);

  const enCours = verifEnCours || creationEnCours;

  const valider = useCallback((): boolean => {
    const e: Partial<Record<keyof FormData, string>> = {};
    if (!form.nom.trim()) e.nom = 'Le nom est requis';
    if (!form.prenom.trim()) e.prenom = 'Le prénom est requis';
    if (!form.dateNaissance) e.dateNaissance = 'La date de naissance est requise';
    if (!form.sexe) e.sexe = 'Le sexe est requis';
    if (!form.motifConsultation.trim()) e.motifConsultation = 'Le motif de consultation est requis';
    setErreurs(e);
    return Object.keys(e).length === 0;
  }, [form]);

  const handleChange = (champ: keyof FormData, valeur: string) => {
    setForm((prev) => ({ ...prev, [champ]: valeur }));
    if (erreurs[champ]) {
      setErreurs((prev) => {
        const next = { ...prev };
        delete next[champ];
        return next;
      });
    }
  };

  const buildInput = () => ({
    nom: form.nom.trim(),
    prenom: form.prenom.trim(),
    dateNaissance: form.dateNaissance,
    sexe: form.sexe,
    telephone: form.telephone.trim() || undefined,
    adresse: form.adresse.trim() || undefined,
    motifConsultation: form.motifConsultation.trim(),
  });

  const soumettre = useCallback(async () => {
    setErreurServeur(null);
    try {
      const { data } = await creerPatient({ variables: { input: buildInput() } });
      if (data?.creerPatient) {
        setForm(INITIAL_FORM);
        setDoublons([]);
        setConfirmationDoublons(false);
        onSuccess?.(data.creerPatient);
      }
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Erreur lors de la création du patient';
      setErreurServeur(message);
    }
  }, [creerPatient, onSuccess, form]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreurServeur(null);
    if (!valider()) return;

    if (confirmationDoublons) {
      await soumettre();
      return;
    }

    try {
      const { data } = await verifierDoublons({ variables: { input: buildInput() } });
      const found: Doublon[] = data?.doublonsPotentiels ?? [];
      if (found.length > 0) {
        setDoublons(found);
      } else {
        await soumettre();
      }
    } catch {
      await soumettre();
    }
  }

  return (
    <form onSubmit={handleSubmit} style={styles.form} noValidate>
      <h2 style={styles.heading}>Enregistrer un patient</h2>

      {erreurServeur && (
        <div role="alert" style={styles.erreur}>{erreurServeur}</div>
      )}

      {doublons.length > 0 && !confirmationDoublons && (
        <div role="alert" style={styles.avertissement}>
          <p style={{ margin: '0 0 8px', fontWeight: 600 }}>
            ⚠ Doublons potentiels détectés
          </p>
          <ul style={{ margin: '0 0 12px', paddingLeft: '20px' }}>
            {doublons.map((d) => (
              <li key={d.id}>
                {d.prenom} {d.nom} — né(e) le {d.dateNaissance}
                {d.telephone ? ` — tél. ${d.telephone}` : ''}
              </li>
            ))}
          </ul>
          <div style={{ display: 'flex', gap: '12px' }}>
            <button
              type="button"
              onClick={() => { setConfirmationDoublons(true); }}
              style={styles.btnSecondary}
            >
              Créer quand même
            </button>
            <button
              type="button"
              onClick={() => { setDoublons([]); }}
              style={styles.btnSecondary}
            >
              Annuler
            </button>
          </div>
        </div>
      )}

      <div style={styles.row}>
        <div style={styles.field}>
          <label htmlFor="pf-nom" style={styles.label}>Nom *</label>
          <input
            id="pf-nom"
            type="text"
            required
            value={form.nom}
            onChange={(e) => handleChange('nom', e.target.value)}
            style={styles.input}
            aria-invalid={!!erreurs.nom}
          />
          {erreurs.nom && <span style={styles.fieldError}>{erreurs.nom}</span>}
        </div>
        <div style={styles.field}>
          <label htmlFor="pf-prenom" style={styles.label}>Prénom *</label>
          <input
            id="pf-prenom"
            type="text"
            required
            value={form.prenom}
            onChange={(e) => handleChange('prenom', e.target.value)}
            style={styles.input}
            aria-invalid={!!erreurs.prenom}
          />
          {erreurs.prenom && <span style={styles.fieldError}>{erreurs.prenom}</span>}
        </div>
      </div>

      <div style={styles.row}>
        <div style={styles.field}>
          <label htmlFor="pf-dateNaissance" style={styles.label}>Date de naissance *</label>
          <input
            id="pf-dateNaissance"
            type="date"
            required
            value={form.dateNaissance}
            onChange={(e) => handleChange('dateNaissance', e.target.value)}
            style={styles.input}
            aria-invalid={!!erreurs.dateNaissance}
          />
          {erreurs.dateNaissance && <span style={styles.fieldError}>{erreurs.dateNaissance}</span>}
        </div>
        <div style={styles.field}>
          <label htmlFor="pf-sexe" style={styles.label}>Sexe *</label>
          <select
            id="pf-sexe"
            required
            value={form.sexe}
            onChange={(e) => handleChange('sexe', e.target.value)}
            style={styles.input}
            aria-invalid={!!erreurs.sexe}
          >
            <option value="">— Sélectionner —</option>
            <option value="M">Masculin</option>
            <option value="F">Féminin</option>
          </select>
          {erreurs.sexe && <span style={styles.fieldError}>{erreurs.sexe}</span>}
        </div>
      </div>

      <div style={styles.field}>
        <label htmlFor="pf-telephone" style={styles.label}>Téléphone</label>
        <input
          id="pf-telephone"
          type="tel"
          inputMode="numeric"
          value={form.telephone}
          onChange={(e) => handleChange('telephone', e.target.value)}
          style={styles.input}
          placeholder="+228 XX XX XX XX"
        />
      </div>

      <div style={styles.field}>
        <label htmlFor="pf-adresse" style={styles.label}>Adresse</label>
        <input
          id="pf-adresse"
          type="text"
          value={form.adresse}
          onChange={(e) => handleChange('adresse', e.target.value)}
          style={styles.input}
        />
      </div>

      <div style={styles.field}>
        <label htmlFor="pf-motif" style={styles.label}>Motif de consultation *</label>
        <textarea
          id="pf-motif"
          required
          value={form.motifConsultation}
          onChange={(e) => handleChange('motifConsultation', e.target.value)}
          style={{ ...styles.input, minHeight: '80px', resize: 'vertical' as const }}
          aria-invalid={!!erreurs.motifConsultation}
        />
        {erreurs.motifConsultation && <span style={styles.fieldError}>{erreurs.motifConsultation}</span>}
      </div>

      <button type="submit" disabled={enCours} style={styles.btnPrimary}>
        {enCours ? 'Enregistrement…' : confirmationDoublons ? 'Confirmer la création' : 'Enregistrer le patient'}
      </button>
    </form>
  );
}


const styles: Record<string, React.CSSProperties> = {
  form: {
    display: 'flex',
    flexDirection: 'column',
    gap: '16px',
    maxWidth: '640px',
  },
  heading: {
    fontSize: '20px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: '0 0 8px',
  },
  row: {
    display: 'flex',
    gap: '16px',
    flexWrap: 'wrap',
  },
  field: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
    flex: '1 1 200px',
  },
  label: {
    fontSize: '14px',
    fontWeight: 500,
    color: '#333',
  },
  input: {
    padding: '12px',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    minHeight: '48px',
    boxSizing: 'border-box',
  },
  fieldError: {
    fontSize: '13px',
    color: '#b91c1c',
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
  avertissement: {
    padding: '16px',
    backgroundColor: '#fffbeb',
    color: '#92400e',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fde68a',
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
    padding: '10px 20px',
    backgroundColor: '#fff',
    color: '#333',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
};
