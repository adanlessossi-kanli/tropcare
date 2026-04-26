'use client';

import React, { useState } from 'react';
import { useQuery, useMutation } from '@apollo/client';
import {
  GET_UTILISATEURS,
  CREER_UTILISATEUR,
  MODIFIER_UTILISATEUR,
  REINITIALISER_MOT_DE_PASSE,
  INVALIDER_SESSION,
} from '@/graphql/admin';

interface Utilisateur {
  id: string;
  nom: string;
  prenom: string;
  email: string;
  role: string;
  actif: boolean;
}

const ROLES = ['medecin', 'infirmier', 'administrateur'] as const;

export default function UserManagement() {
  const { data, loading, error, refetch } = useQuery(GET_UTILISATEURS);
  const [creerUtilisateur] = useMutation(CREER_UTILISATEUR);
  const [modifierUtilisateur] = useMutation(MODIFIER_UTILISATEUR);
  const [reinitialiserMdp] = useMutation(REINITIALISER_MOT_DE_PASSE);
  const [invaliderSession] = useMutation(INVALIDER_SESSION);

  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({ nom: '', prenom: '', email: '', motDePasse: '', role: 'medecin' });
  const [formError, setFormError] = useState('');
  const [actionMsg, setActionMsg] = useState('');
  const [sessionIdInput, setSessionIdInput] = useState('');
  const [showSessionDialog, setShowSessionDialog] = useState(false);

  const utilisateurs: Utilisateur[] = data?.utilisateurs ?? [];

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    try {
      await creerUtilisateur({ variables: { input: formData } });
      setFormData({ nom: '', prenom: '', email: '', motDePasse: '', role: 'medecin' });
      setShowForm(false);
      refetch();
      setActionMsg('Utilisateur créé avec succès');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setFormError(err instanceof Error ? err.message : 'Erreur lors de la création');
    }
  };

  const handleRoleChange = async (id: string, role: string) => {
    try {
      await modifierUtilisateur({ variables: { id, role: role.toUpperCase() } });
      refetch();
      setActionMsg('Rôle modifié avec succès');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  const handleToggleActive = async (id: string, actif: boolean) => {
    try {
      await modifierUtilisateur({ variables: { id, actif: !actif } });
      refetch();
      setActionMsg(actif ? 'Utilisateur désactivé' : 'Utilisateur activé');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  const handleResetPassword = async (userId: string) => {
    if (!confirm('Réinitialiser le mot de passe de cet utilisateur ?')) return;
    try {
      await reinitialiserMdp({ variables: { utilisateurId: userId } });
      setActionMsg('Mot de passe réinitialisé');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  const handleInvalidateSession = async () => {
    if (!sessionIdInput.trim()) return;
    try {
      await invaliderSession({ variables: { sessionId: sessionIdInput.trim() } });
      setSessionIdInput('');
      setShowSessionDialog(false);
      setActionMsg('Session invalidée');
      setTimeout(() => setActionMsg(''), 3000);
    } catch (err: unknown) {
      setActionMsg(err instanceof Error ? err.message : 'Erreur');
      setTimeout(() => setActionMsg(''), 3000);
    }
  };

  return (
    <div style={styles.container}>
      <div style={styles.header}>
        <h3 style={styles.heading}>Gestion des utilisateurs</h3>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button type="button" onClick={() => setShowSessionDialog(!showSessionDialog)} style={styles.btnSecondary}>
            Invalider une session
          </button>
          <button type="button" onClick={() => setShowForm(!showForm)} style={styles.btnPrimary}>
            {showForm ? 'Annuler' : 'Nouvel utilisateur'}
          </button>
        </div>
      </div>

      {actionMsg && <div role="status" style={styles.success}>{actionMsg}</div>}
      {error && <div role="alert" style={styles.erreur}>Erreur : {error.message}</div>}

      {showSessionDialog && (
        <div style={styles.formCard}>
          <h4 style={styles.subHeading}>Invalider une session</h4>
          <div style={styles.formRow}>
            <label htmlFor="session-id" style={styles.label}>ID de session</label>
            <input
              id="session-id"
              type="text"
              value={sessionIdInput}
              onChange={(e) => setSessionIdInput(e.target.value)}
              style={styles.input}
              placeholder="UUID de la session"
            />
            <button type="button" onClick={handleInvalidateSession} style={styles.btnDanger}>
              Invalider
            </button>
          </div>
        </div>
      )}

      {showForm && (
        <form onSubmit={handleCreate} style={styles.formCard}>
          <h4 style={styles.subHeading}>Créer un utilisateur</h4>
          {formError && <div role="alert" style={styles.erreur}>{formError}</div>}
          <div style={styles.formGrid}>
            <div style={styles.field}>
              <label htmlFor="user-nom" style={styles.label}>Nom</label>
              <input id="user-nom" type="text" required value={formData.nom}
                onChange={(e) => setFormData({ ...formData, nom: e.target.value })} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor="user-prenom" style={styles.label}>Prénom</label>
              <input id="user-prenom" type="text" required value={formData.prenom}
                onChange={(e) => setFormData({ ...formData, prenom: e.target.value })} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor="user-email" style={styles.label}>Email</label>
              <input id="user-email" type="email" required value={formData.email}
                onChange={(e) => setFormData({ ...formData, email: e.target.value })} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor="user-mdp" style={styles.label}>Mot de passe</label>
              <input id="user-mdp" type="password" required value={formData.motDePasse}
                onChange={(e) => setFormData({ ...formData, motDePasse: e.target.value })} style={styles.input} />
            </div>
            <div style={styles.field}>
              <label htmlFor="user-role" style={styles.label}>Rôle</label>
              <select id="user-role" value={formData.role}
                onChange={(e) => setFormData({ ...formData, role: e.target.value })} style={styles.input}>
                {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </div>
          </div>
          <button type="submit" style={styles.btnPrimary}>Créer</button>
        </form>
      )}

      {loading && <p role="status" style={styles.loading}>Chargement…</p>}

      {!loading && (
        <div style={styles.tableWrapper}>
          <table style={styles.table}>
            <thead>
              <tr>
                <th style={styles.th}>Nom</th>
                <th style={styles.th}>Email</th>
                <th style={styles.th}>Rôle</th>
                <th style={styles.th}>Statut</th>
                <th style={styles.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {utilisateurs.length === 0 ? (
                <tr><td colSpan={5} style={styles.emptyCell}>Aucun utilisateur.</td></tr>
              ) : (
                utilisateurs.map((u, idx) => (
                  <tr key={u.id} style={idx % 2 === 0 ? styles.rowEven : undefined}>
                    <td style={styles.td}>{u.prenom} {u.nom}</td>
                    <td style={styles.td}>{u.email}</td>
                    <td style={styles.td}>
                      <select value={u.role.toLowerCase()} onChange={(e) => handleRoleChange(u.id, e.target.value)}
                        style={styles.selectSmall} aria-label={`Rôle de ${u.prenom} ${u.nom}`}>
                        {ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
                      </select>
                    </td>
                    <td style={styles.td}>
                      <span style={{ color: u.actif ? '#059669' : '#dc2626', fontWeight: 600 }}>
                        {u.actif ? 'Actif' : 'Inactif'}
                      </span>
                    </td>
                    <td style={styles.td}>
                      <div style={styles.actions}>
                        <button type="button" onClick={() => handleToggleActive(u.id, u.actif)}
                          style={styles.btnSmall} aria-label={u.actif ? `Désactiver ${u.prenom}` : `Activer ${u.prenom}`}>
                          {u.actif ? 'Désactiver' : 'Activer'}
                        </button>
                        <button type="button" onClick={() => handleResetPassword(u.id)}
                          style={styles.btnSmall} aria-label={`Réinitialiser mot de passe de ${u.prenom}`}>
                          Réinit. MDP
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
  header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' },
  heading: { fontSize: '18px', fontWeight: 600, color: '#1a7f5a', margin: 0 },
  subHeading: { fontSize: '16px', fontWeight: 600, color: '#333', margin: '0 0 12px' },
  formCard: { padding: '16px', border: '1px solid #e5e7eb', borderRadius: '8px', backgroundColor: '#fafafa' },
  formGrid: { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))', gap: '12px', marginBottom: '12px' },
  formRow: { display: 'flex', gap: '8px', alignItems: 'flex-end', flexWrap: 'wrap' as const },
  field: { display: 'flex', flexDirection: 'column', gap: '4px' },
  label: { fontSize: '13px', fontWeight: 500, color: '#555' },
  input: { padding: '12px', border: '1px solid #ccc', borderRadius: '6px', fontSize: '16px', minHeight: '48px', minWidth: '48px', boxSizing: 'border-box' as const },
  btnPrimary: { padding: '14px 24px', backgroundColor: '#1a7f5a', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnSecondary: { padding: '14px 24px', backgroundColor: '#fff', color: '#1a7f5a', border: '2px solid #1a7f5a', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnDanger: { padding: '14px 24px', backgroundColor: '#dc2626', color: '#fff', border: 'none', borderRadius: '6px', fontSize: '16px', fontWeight: 600, cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  btnSmall: { padding: '8px 14px', backgroundColor: '#f3f4f6', color: '#333', border: '1px solid #d1d5db', borderRadius: '4px', fontSize: '13px', cursor: 'pointer', minHeight: '48px', minWidth: '48px' },
  selectSmall: { padding: '8px', border: '1px solid #ccc', borderRadius: '4px', fontSize: '14px', minHeight: '48px', minWidth: '48px' },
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
