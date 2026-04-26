'use client';

import React, { useCallback, useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import { GET_DOCUMENTS_CONNAISSANCES, SUPPRIMER_DOCUMENT } from '@/graphql/admin';
import { useAuth } from '@/lib/auth-context';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface DocumentConnaissances {
  id: string;
  nomFichier: string;
  format: string;
  tailleOctets: number;
  categorie: string | null;
  datePublication: string | null;
  chargePar: { id: string; nom: string; prenom: string } | null;
  creeLe: string;
}

interface DocumentEdge {
  node: DocumentConnaissances;
  cursor: string;
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} o`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} Ko`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} Mo`;
}

export default function KnowledgeBaseManagement() {
  const { getAccessToken } = useAuth();
  const { data, loading, error, refetch } = useQuery(GET_DOCUMENTS_CONNAISSANCES, {
    variables: { first: 50 },
  });
  const [supprimerDocument] = useMutation(SUPPRIMER_DOCUMENT);

  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [actionMsg, setActionMsg] = useState('');

  const edges: DocumentEdge[] = data?.documentsConnaissances?.edges ?? [];
  const documents = edges.map((e) => e.node);

  const handleUpload = useCallback(async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadError('');
    try {
      const token = await getAccessToken();
      const formData = new FormData();
      formData.append('file', file);
      const res = await fetch(`${API_URL}/api/v1/documents/upload`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: formData,
        credentials: 'include',
      });
      if (!res.ok) {
        const body = await res.json().catch(() => ({ message: res.statusText }));
        throw new Error(body.message || `Erreur ${res.status}`);
      }
      refetch();
      setActionMsg('Document chargé avec succès');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : 'Erreur lors du chargement');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  }, [getAccessToken, refetch]);

  const handleDelete = async (id: string, nom: string) => {
    if (!confirm(`Supprimer le document « ${nom} » ?`)) return;
    try {
      await supprimerDocument({ variables: { id } });
      refetch();
      setActionMsg('Document supprimé');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  return (
    <div style={styles.container}>
      <div style={styles.header}>
        <h3 style={styles.heading}>Base de connaissances</h3>
        <label style={styles.btnPrimary}>
          {uploading ? 'Chargement…' : 'Charger un document'}
          <input type="file" accept=".pdf,.docx,.txt,.xlsx,.xls" onChange={handleUpload}
            style={{ display: 'none' }} disabled={uploading} />
        </label>
      </div>

      {actionMsg && <div role="status" style={styles.success}>{actionMsg}</div>}
      {uploadError && <div role="alert" style={styles.erreur}>{uploadError}</div>}
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}
      {loading && <p role="status" style={styles.loading}>Chargement…</p>}

      {!loading && (
        <div style={styles.tableWrapper}>
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Nom du fichier</th>
                <th style={styles.th}>Format</th>
                <th style={styles.th}>Taille</th>
                <th style={styles.th}>Catégorie</th>
                <th style={styles.th}>Chargé par</th>
                <th style={styles.th}>Date</th>
                <th style={styles.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {documents.length === 0 ? (
                <tr><td colSpan={7} style={styles.emptyCell}>Aucun document.</td></tr>
              ) : (
                documents.map((doc, idx) => (
                  <tr key={doc.id} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                    <td style={styles.td}>{doc.nomFichier}</td>
                    <td style={styles.td}>{doc.format?.toUpperCase()}</td>
                    <td style={styles.td}>{formatSize(doc.tailleOctets)}</td>
                    <td style={styles.td}>{doc.categorie || '—'}</td>
                    <td style={styles.td}>{doc.chargePar ? `${doc.chargePar.prenom} ${doc.chargePar.nom}` : '—'}</td>
                    <td style={styles.td}>{doc.creeLe ? new Date(doc.creeLe).toLocaleDateString('fr-FR') : '—'}</td>
                    <td style={styles.td}>
                      <button type="button" onClick={() => handleDelete(doc.id, doc.nomFichier)}
                        style={styles.btnDanger} aria-label={`Supprimer ${doc.nomFichier}`}>
                        Supprimer
                      </button>
                    </td>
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
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px', display: 'inline-flex', alignItems: 'center' },
  btnDanger: { padding: '8px 14px', backgroundColor: '#dc2626', color: '#fff', border: 'none', borderRadius: '4px', fontSize: '13px', cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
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
