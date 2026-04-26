'use client';

import React, { useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import { GET_DONNEES_RAM, IMPORTER_DONNEES_RAM } from '@/graphql/admin';

interface DonneesRAM {
  id: string;
  pathogene: string;
  antibiotique: string;
  tauxResistance: number;
  dateMiseAJour: string | null;
}

interface RAMRow {
  pathogene: string;
  antibiotique: string;
  tauxResistance: string;
}

const emptyRow = (): RAMRow => ({ pathogene: '', antibiotique: '', tauxResistance: '' });

export default function RAMDataImport() {
  const { data, loading, error, refetch } = useQuery(GET_DONNEES_RAM);
  const [importerDonnees] = useMutation(IMPORTER_DONNEES_RAM);

  const [rows, setRows] = useState<RAMRow[]>([emptyRow()]);
  const [actionMsg, setActionMsg] = useState('');
  const [importError, setImportError] = useState('');

  const donneesRAM: DonneesRAM[] = data?.donneesRAM ?? [];

  const updateRow = (idx: number, field: keyof RAMRow, value: string) => {
    setRows((prev) => prev.map((r, i) => i === idx ? { ...r, [field]: value } : r));
  };

  const addRow = () => setRows((prev) => [...prev, emptyRow()]);

  const removeRow = (idx: number) => {
    if (rows.length <= 1) return;
    setRows((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleImport = async (e: React.FormEvent) => {
    e.preventDefault();
    setImportError('');
    const valid = rows.filter((r) => r.pathogene.trim() && r.antibiotique.trim() && r.tauxResistance.trim());
    if (valid.length === 0) {
      setImportError('Veuillez remplir au moins une ligne complète.');
      return;
    }
    const donnees = valid.map((r) => ({
      pathogene: r.pathogene.trim(),
      antibiotique: r.antibiotique.trim(),
      tauxResistance: parseFloat(r.tauxResistance),
    }));
    if (donnees.some((d) => isNaN(d.tauxResistance) || d.tauxResistance < 0 || d.tauxResistance > 1)) {
      setImportError('Le taux de résistance doit être un nombre entre 0 et 1.');
      return;
    }
    try {
      await importerDonnees({ variables: { donnees } });
      setRows([emptyRow()]);
      refetch();
      setActionMsg('Données RAM importées avec succès');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setImportError(err instanceof Error ? err.message : 'Erreur lors de l\'import');
    }
  };

  return (
    <div style={styles.container}>
      <h3 style={styles.heading}>Import des données RAM</h3>
      {actionMsg && <div role="status" style={styles.success}>{actionMsg}</div>}
      {importError && <div role="alert" style={styles.erreur}>{importError}</div>}
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}

      <form onSubmit={handleImport} style={styles.formCard}>
        <h4 style={styles.subHeading}>Nouvelles données</h4>
        {rows.map((row, idx) => (
          <div key={idx} style={styles.importRow}>
            <div style={styles.field}>
              <label htmlFor={`ram-path-${idx}`} style={styles.label}>Pathogène</label>
              <input id={`ram-path-${idx}`} type="text" value={row.pathogene}
                onChange={(e) => updateRow(idx, 'pathogene', e.target.value)} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor={`ram-anti-${idx}`} style={styles.label}>Antibiotique</label>
              <input id={`ram-anti-${idx}`} type="text" value={row.antibiotique}
                onChange={(e) => updateRow(idx, 'antibiotique', e.target.value)} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor={`ram-taux-${idx}`} style={styles.label}>Taux (0-1)</label>
              <input id={`ram-taux-${idx}`} type="number" step="0.01" min="0" max="1"
                value={row.tauxResistance} inputMode="decimal"
                onChange={(e) => updateRow(idx, 'tauxResistance', e.target.value)} style={styles.input} />
            </div>
            {rows.length > 1 && (
              <button type="button" onClick={() => removeRow(idx)} style={styles.btnRemove}
                aria-label={`Supprimer la ligne ${idx + 1}`}>✕</button>
            )}
          </div>
        ))}
        <div style={styles.formActions}>
          <button type="button" onClick={addRow} style={styles.btnSecondary}>+ Ajouter une ligne</button>
          <button type="submit" style={styles.btnPrimary}>Importer</button>
        </div>
      </form>

      <h4 style={styles.subHeading}>Données existantes</h4>
      {loading && <p role="status" style={styles.loading}>Chargement…</p>}
      {!loading && (
        <div style={styles.tableWrapper}>
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Pathogène</th>
                <th style={styles.th}>Antibiotique</th>
                <th style={{ ...styles.th, textAlign: 'right' }}>Taux de résistance</th>
                <th style={styles.th}>Dernière mise à jour</th>
              </tr>
            </thead>
            <tbody>
              {donneesRAM.length === 0 ? (
                <tr><td colSpan={4} style={styles.emptyCell}>Aucune donnée RAM.</td></tr>
              ) : (
                donneesRAM.map((d, idx) => (
                  <tr key={d.id} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                    <td style={styles.td}>{d.pathogene}</td>
                    <td style={styles.td}>{d.antibiotique}</td>
                    <td style={{ ...styles.td, textAlign: 'right', fontWeight: 600 }}>
                      {(d.tauxResistance * 100).toFixed(1)} %
                    </td>
                    <td style={styles.td}>{d.dateMiseAJour ? new Date(d.dateMiseAJour).toLocaleDateString('fr-FR') : '—'}</td>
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
  container: { display: 'flex', flexDirection: 'column', gap: '16px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  subHeading: { fontSize: '16px', fontWeight: 600, color: '#333', margin: '0' },
  formCard: { padding: '16px', border: '1px solid #e5e7eb', borderRadius: '8px', backgroundColor: '#fafafa', display: 'flex', flexDirection: 'column', gap: '12px' },
  importRow: { display: 'flex', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap' as const },
  field: { display: 'flex', flexDirection: 'column', gap: '4px', flex: 1, minWidth: '140px' },
  label: { fontSize: '13px', fontWeight: 500, color: '#555' },
  input: { padding: '12px', border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const },
  formActions: { display: 'flex', gap: '8px', justifyContent: 'flex-end', flexWrap: 'wrap' as const },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnSecondary: { padding: '14px 24px', backgroundColor: '#fff', color: '#1a7f5a', border: '2px solid #1a7f5a', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnRemove: { padding: '8px 14px', backgroundColor: '#fef2f2', color: '#dc2626', border: '1px solid #fecaca', borderRadius: '4px', fontSize: '16px', cursor: 'pointer', minHeight: '48px', minWidth: '48px', alignSelf: 'flex-end' },
  success: { padding: '12px', backgroundColor: '#ecfdf5', color: '#065f46', borderRadius: '6px', fontSize: '14px', border: '1px solid #a7f3d0' },
  erreur: { padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c', borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca' },
  loading: { fontSize: '14px', color: '#9ca3af' },
  tableWrapper: { overflowX: 'auto' as const },
  table: { width: '100%', borderCollapse: 'collapse' as const, fontSize: '14px' },
  th: { textAlign: 'left' as const, padding: '12px 16px', backgroundColor: '#f9fafb', borderBottom: '2px solid #e5e7eb', color: '#333', fontWeight: 600, fontSize: '13px', textTransform: 'uppercase' as const, letterSpacing: '0.5px' },
  td: { padding: '12px 16px', borderBottom: '1px solid #e5e7eb', color: '#333' },
  rowEven: { backgroundColor: '#f9fafb' },
  emptyCell: { padding: '24px 16px', textAlign: 'center' as const, color: '#9ca3af', fontStyle: 'italic' as const },
};
