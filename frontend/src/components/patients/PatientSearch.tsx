'use client';

import React, { FormEvent, useState } from 'react';
import { useLazyQuery } from '@apollo/client';
import { RECHERCHER_PATIENTS } from '@/graphql/patients';

interface PatientResult {
  id: string;
  nom: string;
  prenom: string;
  dateNaissance: string;
  sexe: string;
  telephone?: string;
  statutPriseEnCharge: string;
  motifConsultation: string;
}

interface PatientSearchProps {
  onSelect?: (patientId: string) => void;
}

const STATUT_LABELS: Record<string, string> = {
  EN_ATTENTE: 'En attente',
  EN_TRAITEMENT: 'En traitement',
  SORTI_GUERISON: 'Sorti (guérison)',
  SORTI_CONTRE_AVIS: 'Sorti (contre avis)',
  TRANSFERE: 'Transféré',
  DECEDE: 'Décédé',
};

export default function PatientSearch({ onSelect }: PatientSearchProps) {
  const [terme, setTerme] = useState('');
  const [resultats, setResultats] = useState<PatientResult[]>([]);
  const [totalCount, setTotalCount] = useState(0);
  const [aRecherche, setARecherche] = useState(false);

  const [rechercher, { loading }] = useLazyQuery(RECHERCHER_PATIENTS, {
    fetchPolicy: 'network-only',
    onCompleted(data) {
      const edges = data?.rechercherPatients?.edges ?? [];
      setResultats(edges.map((e: { node: PatientResult }) => e.node));
      setTotalCount(data?.rechercherPatients?.totalCount ?? 0);
      setARecherche(true);
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const t = terme.trim();
    if (!t) return;
    rechercher({ variables: { terme: t, first: 20 } });
  }

  return (
    <div style={styles.container}>
      <form onSubmit={handleSubmit} style={styles.searchBar}>
        <input
          type="search"
          value={terme}
          onChange={(e) => setTerme(e.target.value)}
          placeholder="Rechercher par nom, identifiant ou téléphone…"
          style={styles.input}
          aria-label="Rechercher un patient"
        />
        <button type="submit" disabled={loading || !terme.trim()} style={styles.btn}>
          {loading ? 'Recherche…' : 'Rechercher'}
        </button>
      </form>

      {aRecherche && (
        <div style={styles.results}>
          <p style={styles.count}>
            {totalCount} résultat{totalCount !== 1 ? 's' : ''} trouvé{totalCount !== 1 ? 's' : ''}
          </p>
          {resultats.length === 0 ? (
            <p style={styles.empty}>Aucun patient trouvé pour « {terme} ».</p>
          ) : (
            <div style={styles.list}>
              {resultats.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => onSelect?.(p.id)}
                  style={styles.resultItem}
                >
                  <div style={styles.resultMain}>
                    <span style={styles.resultName}>
                      {p.prenom} {p.nom}
                    </span>
                    <span style={styles.resultBadge}>
                      {STATUT_LABELS[p.statutPriseEnCharge] ?? p.statutPriseEnCharge}
                    </span>
                  </div>
                  <div style={styles.resultMeta}>
                    <span>Né(e) le {p.dateNaissance}</span>
                    {p.telephone && <span>Tél. {p.telephone}</span>}
                    <span>{p.motifConsultation}</span>
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    fontFamily: 'system-ui, -apple-system, sans-serif',
  },
  searchBar: {
    display: 'flex',
    gap: '12px',
    marginBottom: '16px',
    flexWrap: 'wrap',
  },
  input: {
    flex: '1 1 300px',
    padding: '12px',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    minHeight: '48px',
    boxSizing: 'border-box',
  },
  btn: {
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
  results: {
    marginTop: '8px',
  },
  count: {
    fontSize: '14px',
    color: '#6b7280',
    margin: '0 0 12px',
  },
  empty: {
    color: '#9ca3af',
    fontStyle: 'italic',
    fontSize: '14px',
  },
  list: {
    display: 'flex',
    flexDirection: 'column',
    gap: '8px',
  },
  resultItem: {
    display: 'flex',
    flexDirection: 'column',
    gap: '4px',
    padding: '16px',
    border: '1px solid #e5e7eb',
    borderRadius: '8px',
    backgroundColor: '#fff',
    cursor: 'pointer',
    textAlign: 'left',
    width: '100%',
    minHeight: '48px',
    fontSize: '14px',
  },
  resultMain: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  resultName: {
    fontWeight: 600,
    color: '#1a7f5a',
  },
  resultBadge: {
    padding: '2px 8px',
    backgroundColor: '#e0f2fe',
    color: '#0369a1',
    borderRadius: '10px',
    fontSize: '12px',
  },
  resultMeta: {
    display: 'flex',
    gap: '16px',
    fontSize: '13px',
    color: '#6b7280',
    flexWrap: 'wrap',
  },
};
