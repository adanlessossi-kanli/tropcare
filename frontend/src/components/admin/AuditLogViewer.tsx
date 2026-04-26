'use client';

import React, { useState } from 'react';
import { useLazyQuery } from '@apollo/client';
import { GET_JOURNAUX_AUDIT } from '@/graphql/admin';

interface JournalAudit {
  id: string;
  utilisateur: { id: string; nom: string; prenom: string } | null;
  typeAction: string;
  entiteType: string | null;
  entiteId: string | null;
  details: unknown;
  correlationId: string | null;
  horodatage: string;
}

interface AuditEdge {
  node: JournalAudit;
  cursor: string;
}

const TYPES_ACTION = [
  { value: '', label: 'Tous' },
  { value: 'lecture', label: 'Lecture' },
  { value: 'creation', label: 'Création' },
  { value: 'modification', label: 'Modification' },
  { value: 'suppression', label: 'Suppression' },
  { value: 'pipeline', label: 'Pipeline' },
  { value: 'connexion', label: 'Connexion' },
  { value: 'deconnexion', label: 'Déconnexion' },
];

export default function AuditLogViewer() {
  const [filtre, setFiltre] = useState({
    utilisateurId: '',
    patientId: '',
    typeAction: '',
    dateDebut: '',
    dateFin: '',
  });

  const [fetchLogs, { data, loading, error }] = useLazyQuery(GET_JOURNAUX_AUDIT);

  const edges: AuditEdge[] = data?.journauxAudit?.edges ?? [];
  const logs = edges.map((e) => e.node);
  const totalCount = data?.journauxAudit?.totalCount ?? 0;

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const f: Record<string, string> = {};
    if (filtre.utilisateurId.trim()) f.utilisateurId = filtre.utilisateurId.trim();
    if (filtre.patientId.trim()) f.patientId = filtre.patientId.trim();
    if (filtre.typeAction) f.typeAction = filtre.typeAction;
    if (filtre.dateDebut) f.dateDebut = filtre.dateDebut;
    if (filtre.dateFin) f.dateFin = filtre.dateFin;
    fetchLogs({ variables: { filtre: f, first: 50 } });
  };

  return (
    <div style={styles.container}>
      <h3 style={styles.heading}>Journaux d&apos;audit</h3>
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}

      <form onSubmit={handleSearch} style={styles.filterCard}>
        <div style={styles.filterGrid}>
          <div style={styles.field}>
            <label htmlFor="audit-user" style={styles.label}>ID utilisateur</label>
            <input id="audit-user" type="text" value={filtre.utilisateurId}
              onChange={(e) => setFiltre({ ...filtre, utilisateurId: e.target.value })}
              style={styles.input} placeholder="UUID" />
          </div>
          <div style={styles.field}>
            <label htmlFor="audit-patient" style={styles.label}>ID patient</label>
            <input id="audit-patient" type="text" value={filtre.patientId}
              onChange={(e) => setFiltre({ ...filtre, patientId: e.target.value })}
              style={styles.input} placeholder="UUID" />
          </div>
          <div style={styles.field}>
            <label htmlFor="audit-action" style={styles.label}>Type d&apos;action</label>
            <select id="audit-action" value={filtre.typeAction}
              onChange={(e) => setFiltre({ ...filtre, typeAction: e.target.value })} style={styles.input}>
              {TYPES_ACTION.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
            </select>
          </div>
          <div style={styles.field}>
            <label htmlFor="audit-debut" style={styles.label}>Date début</label>
            <input id="audit-debut" type="date" value={filtre.dateDebut}
              onChange={(e) => setFiltre({ ...filtre, dateDebut: e.target.value })} style={styles.input} />
          </div>
          <div style={styles.field}>
            <label htmlFor="audit-fin" style={styles.label}>Date fin</label>
            <input id="audit-fin" type="date" value={filtre.dateFin}
              onChange={(e) => setFiltre({ ...filtre, dateFin: e.target.value })} style={styles.input} />
          </div>
        </div>
        <button type="submit" style={styles.btnPrimary}>Rechercher</button>
      </form>

      {loading && <p role="status" style={styles.loading}>Chargement…</p>}

      {data && (
        <>
          <p style={styles.totalLabel}>{totalCount} entrée{totalCount !== 1 ? 's' : ''} trouvée{totalCount !== 1 ? 's' : ''}</p>
          <div style={styles.tableWrapper}>
            <table style={styles.table}>
              <thead>
                <tr>
                  <th style={styles.th}>Date</th>
                  <th style={styles.th}>Utilisateur</th>
                  <th style={styles.th}>Action</th>
                  <th style={styles.th}>Entité</th>
                  <th style={styles.th}>Corrélation</th>
                </tr>
              </thead>
              <tbody>
                {logs.length === 0 ? (
                  <tr><td colSpan={5} style={styles.emptyCell}>Aucun journal trouvé.</td></tr>
                ) : (
                  logs.map((log, idx) => (
                    <tr key={log.id} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                      <td style={styles.td}>{new Date(log.horodatage).toLocaleString('fr-FR')}</td>
                      <td style={styles.td}>
                        {log.utilisateur ? `${log.utilisateur.prenom} ${log.utilisateur.nom}` : '—'}
                      </td>
                      <td style={styles.td}>
                        <span style={styles.badge}>{log.typeAction}</span>
                      </td>
                      <td style={styles.td}>
                        {log.entiteType ? `${log.entiteType}` : '—'}
                        {log.entiteId ? ` (${log.entiteId.slice(0, 8)}…)` : ''}
                      </td>
                      <td style={{ ...styles.td, fontSize: '12px', fontFamily: 'monospace' }}>
                        {log.correlationId ? log.correlationId.slice(0, 12) + '…' : '—'}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: { display: 'flex', flexDirection: 'column', gap: '16px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  filterCard: { padding: '16px', border: '1px solid #e5e7eb', borderRadius: '8px', backgroundColor: '#fafafa', display: 'flex', flexDirection: 'column', gap: '12px' },
  filterGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(180px, 1fr))', gap: '12px' },
  field: { display: 'flex', flexDirection: 'column', gap: '4px' },
  label: { fontSize: '13px', fontWeight: 500, color: '#555' },
  input: { padding: '12px', border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px', alignSelf: 'flex-start' },
  totalLabel: { fontSize: '14px', color: '#6b7280', margin: 0 },
  badge: { display: 'inline-block', padding: '4px 10px', backgroundColor: '#e0f2fe', color: '#0369a1', borderRadius: '12px', fontSize: '12px', fontWeight: 600 },
  erreur: { padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c', borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca' },
  loading: { fontSize: '14px', color: '#9ca3af' },
  tableWrapper: { overflowX: 'auto' as const },
  table: { width: '100%', borderCollapse: 'collapse' as const, fontSize: '14px' },
  th: { textAlign: 'left' as const, padding: '12px 16px', backgroundColor: '#f9fafb', borderBottom: '2px solid #e5e7eb', color: '#333', fontWeight: 600, fontSize: '13px', textTransform: 'uppercase' as const, letterSpacing: '0.5px' },
  td: { padding: '12px 16px', borderBottom: '1px solid #e5e7eb', color: '#333' },
  rowEven: { backgroundColor: '#f9fafb' },
  emptyCell: { padding: '24px 16px', textAlign: 'center' as const, color: '#9ca3af', fontStyle: 'italic' as const },
};
