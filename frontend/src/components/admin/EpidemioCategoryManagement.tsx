'use client';

import React, { useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import {
  GET_CATEGORIES_EPIDEMIO,
  AJOUTER_CATEGORIE_EPIDEMIO,
  MODIFIER_CATEGORIE_EPIDEMIO,
  DESACTIVER_CATEGORIE_EPIDEMIO,
  REACTIVER_CATEGORIE_EPIDEMIO,
} from '@/graphql/admin';

interface CategorieEpidemio {
  id: string;
  nom: string;
  active: boolean;
}

export default function EpidemioCategoryManagement() {
  const { data, loading, error, refetch } = useQuery(GET_CATEGORIES_EPIDEMIO);
  const [ajouterCategorie] = useMutation(AJOUTER_CATEGORIE_EPIDEMIO);
  const [modifierCategorie] = useMutation(MODIFIER_CATEGORIE_EPIDEMIO);
  const [desactiverCategorie] = useMutation(DESACTIVER_CATEGORIE_EPIDEMIO);
  const [reactiverCategorie] = useMutation(REACTIVER_CATEGORIE_EPIDEMIO);

  const [newName, setNewName] = useState('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const [actionMsg, setActionMsg] = useState('');
  const [formError, setFormError] = useState('');

  const categories: CategorieEpidemio[] = data?.categoriesEpidemio ?? [];

  const showMsg = (msg: string) => { setActionMsg(msg); setTimeout(() => setActionMsg(''), 3000); };

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setFormError('');
    try {
      await ajouterCategorie({ variables: { nom: newName.trim() } });
      setNewName('');
      refetch();
      showMsg('Catégorie ajoutée');
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : 'Erreur');
    }
  };

  const handleEdit = async (id: string) => {
    if (!editName.trim()) return;
    try {
      await modifierCategorie({ variables: { id, nom: editName.trim() } });
      setEditingId(null);
      refetch();
      showMsg('Catégorie modifiée');
    } catch (err: unknown) {
      showMsg(err instanceof Error ? err.message : 'Erreur');
    }
  };

  const handleToggle = async (cat: CategorieEpidemio) => {
    try {
      if (cat.active) {
        await desactiverCategorie({ variables: { id: cat.id } });
        showMsg(`« ${cat.nom} » désactivée`);
      } else {
        await reactiverCategorie({ variables: { id: cat.id } });
        showMsg(`« ${cat.nom} » réactivée`);
      }
      refetch();
    } catch (err: unknown) {
      showMsg(err instanceof Error ? err.message : 'Erreur');
    }
  };

  return (
    <div style={styles.container}>
      <h3 style={styles.heading}>Catégories épidémiologiques</h3>
      {actionMsg && <div role="status" style={styles.success}>{actionMsg}</div>}
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}

      <form onSubmit={handleAdd} style={styles.addRow}>
        <input
          type="text"
          value={newName}
          onChange={(e) => setNewName(e.target.value)}
          placeholder="Nouvelle catégorie"
          style={styles.input}
          aria-label="Nom de la nouvelle catégorie"
        />
        <button type="submit" style={styles.btnPrimary}>Ajouter</button>
      </form>
      {formError && <div role="alert" style={styles.erreur}>{formError}</div>}

      {loading && <p role="status" style={styles.loading}>Chargement…</p>}

      {!loading && (
        <div style={styles.tableWrapper}>
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Nom</th>
                <th style={styles.th}>Statut</th>
                <th style={styles.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {categories.length === 0 ? (
                <tr><td colSpan={3} style={styles.emptyCell}>Aucune catégorie.</td></tr>
              ) : (
                categories.map((cat, idx) => (
                  <tr key={cat.id} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                    <td style={styles.td}>
                      {editingId === cat.id ? (
                        <div style={styles.editRow}>
                          <input type="text" value={editName} onChange={(e) => setEditName(e.target.value)}
                            style={styles.inputSmall} aria-label={`Modifier le nom de ${cat.nom}`} />
                          <button type="button" onClick={() => handleEdit(cat.id)} style={styles.btnSmall}>Enregistrer</button>
                          <button type="button" onClick={() => setEditingId(null)} style={styles.btnSmall}>Annuler</button>
                        </div>
                      ) : cat.nom}
                    </td>
                    <td style={styles.td}>
                      <span style={{ color: cat.active ? '#059669' : '#dc2626', fontWeight: 600 }}>
                        {cat.active ? 'Active' : 'Inactive'}
                      </span>
                    </td>
                    <td style={styles.td}>
                      <div style={styles.actions}>
                        {editingId !== cat.id && (
                          <button type="button" onClick={() => { setEditingId(cat.id); setEditName(cat.nom); }}
                            style={styles.btnSmall} aria-label={`Modifier ${cat.nom}`}>
                            Modifier
                          </button>
                        )}
                        <button type="button" onClick={() => handleToggle(cat)} style={styles.btnSmall}
                          aria-label={cat.active ? `Désactiver ${cat.nom}` : `Réactiver ${cat.nom}`}>
                          {cat.active ? 'Désactiver' : 'Réactiver'}
                        </button>
                      </div>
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
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  addRow: { display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' as const },
  editRow: { display: 'flex', gap: '8px', alignItems: 'center' },
  input: { padding: '12px', border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const, flex: 1 },
  inputSmall: { padding: '8px', border: '1px solid #ccc', borderRadius: '4px', fontSize: '14px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnSmall: { padding: '8px 14px', backgroundColor: '#f3f4f6', color: '#333', border: '1px solid #d1d5db', borderRadius: '4px', fontSize: '13px', cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  success: { padding: '12px', backgroundColor: '#ecfdf5', color: '#065f46', borderRadius: '6px', fontSize: '14px', border: '1px solid #a7f3d0' },
  erreur: { padding: '12px', backgroundColor: '#fef2f2', color: '#b91c1c', borderRadius: '6px', fontSize: '14px', border: '1px solid #fecaca' },
  loading: { fontSize: '14px', color: '#9ca3af' },
  tableWrapper: { overflowX: 'auto' as const },
  table: { width: '100%', borderCollapse: 'collapse' as const, fontSize: '14px' },
  th: { textAlign: 'left' as const, padding: '12px 16px', backgroundColor: '#f9fafb', borderBottom: '2px solid #e5e7eb', color: '#333', fontWeight: 600, fontSize: '13px', textTransform: 'uppercase' as const, letterSpacing: '0.5px' },
  td: { padding: '12px 16px', borderBottom: '1px solid #e5e7eb', color: '#333' },
  rowEven: { backgroundColor: '#f9fafb' },
  emptyCell: { padding: '24px 16px', textAlign: 'center' as const, color: '#9ca3af', fontStyle: 'italic' as const },
  actions: { display: 'flex', gap: '8px', flexWrap: 'wrap' as const },
};
