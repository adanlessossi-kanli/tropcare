'use client';

import React, { useCallback, useState } from 'react';
import { useQuery } from '@apollo/client';
import { STATISTIQUES_EPIDEMIO } from '@/graphql/epidemiology';

export interface CategorieEpidemio {
  id: string;
  nom: string;
  active: boolean;
}

export interface StatistiqueEpidemio {
  categorie: CategorieEpidemio;
  nombreCas: number;
  periode: string;
}

function formatDate(date: Date): string {
  const y = date.getFullYear();
  const m = String(date.getMonth() + 1).padStart(2, '0');
  const d = String(date.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function getDefaultDateDebut(): string {
  const d = new Date();
  d.setDate(d.getDate() - 30);
  return formatDate(d);
}

function getDefaultDateFin(): string {
  return formatDate(new Date());
}

export default function EpidemioDashboard() {
  const [dateDebut, setDateDebut] = useState(getDefaultDateDebut);
  const [dateFin, setDateFin] = useState(getDefaultDateFin);

  const { data, loading, error, refetch } = useQuery(STATISTIQUES_EPIDEMIO, {
    variables: { dateDebut, dateFin },
  });

  const statistiques: StatistiqueEpidemio[] = (data?.statistiquesEpidemio ?? []).filter(
    (s: StatistiqueEpidemio) => s && s.categorie,
  );
  const totalCas = statistiques.reduce((sum, s) => sum + s.nombreCas, 0);

  const handleRechercher = useCallback(() => {
    refetch({ dateDebut, dateFin });
  }, [dateDebut, dateFin, refetch]);

  return (
    <div style={styles.container}>
      <h2 style={styles.heading}>Tableau de bord épidémiologique</h2>

      {/* Date range picker */}
      <fieldset style={styles.fieldset}>
        <legend style={styles.legend}>Période d'analyse</legend>
        <div style={styles.dateRow}>
          <div style={styles.field}>
            <label htmlFor="epi-date-debut" style={styles.label}>Date de début</label>
            <input
              id="epi-date-debut"
              type="date"
              value={dateDebut}
              onChange={(e) => setDateDebut(e.target.value)}
              style={styles.input}
            />
          </div>
          <div style={styles.field}>
            <label htmlFor="epi-date-fin" style={styles.label}>Date de fin</label>
            <input
              id="epi-date-fin"
              type="date"
              value={dateFin}
              onChange={(e) => setDateFin(e.target.value)}
              style={styles.input}
            />
          </div>
          <button
            type="button"
            onClick={handleRechercher}
            style={styles.btnPrimary}
            aria-label="Rechercher les statistiques"
          >
            Rechercher
          </button>
        </div>
      </fieldset>

      {/* Error */}
      {error && (
        <div role="alert" style={styles.erreur}>
          Erreur lors du chargement des statistiques : {error.message}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <p style={styles.loading} role="status">Chargement des statistiques…</p>
      )}

      {/* Summary */}
      {!loading && !error && (
        <div style={styles.summary} aria-label="Résumé des cas">
          <span style={styles.summaryLabel}>Total des cas sur la période :</span>
          <span style={styles.summaryValue}>{totalCas}</span>
        </div>
      )}

      {/* Statistics table */}
      {!loading && !error && (
        <div style={styles.tableWrapper} role="region" aria-label="Statistiques épidémiologiques">
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Catégorie</th>
                <th style={{ ...styles.th, textAlign: 'right' }}>Nombre de cas</th>
                <th style={styles.th}>Période</th>
              </tr>
            </thead>
            <tbody>
              {statistiques.length === 0 ? (
                <tr>
                  <td colSpan={3} style={styles.emptyCell}>
                    Aucune donnée pour la période sélectionnée.
                  </td>
                </tr>
              ) : (
                statistiques.map((stat, idx) => (
                  <tr key={`${stat.categorie.id}-${stat.periode}-${idx}`} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                    <td style={styles.td}>{stat.categorie.nom}</td>
                    <td style={{ ...styles.td, textAlign: 'right', fontWeight: 600 }}>{stat.nombreCas}</td>
                    <td style={styles.td}>{stat.periode}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
  },
  heading: {
    fontSize: '20px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: 0,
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
  dateRow: {
    display: 'flex',
    gap: '12px',
    alignItems: 'flex-end',
    flexWrap: 'wrap' as const,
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
    minWidth: '48px',
    boxSizing: 'border-box' as const,
  },
  btnPrimary: {
    padding: '14px 24px',
    backgroundColor: '#1a7f5a',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '16px',
    fontWeight: 600,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
    whiteSpace: 'nowrap' as const,
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
  loading: {
    fontSize: '14px',
    color: '#9ca3af',
  },
  summary: {
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    padding: '12px 16px',
    backgroundColor: '#ecfdf5',
    borderRadius: '8px',
    border: '1px solid #a7f3d0',
  },
  summaryLabel: {
    fontSize: '15px',
    color: '#065f46',
    fontWeight: 500,
  },
  summaryValue: {
    fontSize: '20px',
    fontWeight: 700,
    color: '#1a7f5a',
  },
  tableWrapper: {
    overflowX: 'auto' as const,
  },
  table: {
    width: '100%',
    borderCollapse: 'collapse' as const,
    fontSize: '14px',
  },
  th: {
    textAlign: 'left' as const,
    padding: '12px 16px',
    backgroundColor: '#f9fafb',
    borderBottom: '2px solid #e5e7eb',
    color: '#333',
    fontWeight: 600,
    fontSize: '13px',
    textTransform: 'uppercase' as const,
    letterSpacing: '0.5px',
  },
  td: {
    padding: '12px 16px',
    borderBottom: '1px solid #e5e7eb',
    color: '#333',
  },
  rowEven: {
    backgroundColor: '#f9fafb',
  },
  emptyCell: {
    padding: '24px 16px',
    textAlign: 'center' as const,
    color: '#9ca3af',
    fontStyle: 'italic' as const,
  },
};
