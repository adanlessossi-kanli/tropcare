'use client';

import React, { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import { changePassword, ApiError } from '@/lib/api';

export default function ChangementMotDePassePage() {
  const { accessToken, utilisateur, logout } = useAuth();
  const router = useRouter();
  const [ancienMotDePasse, setAncienMotDePasse] = useState('');
  const [nouveauMotDePasse, setNouveauMotDePasse] = useState('');
  const [confirmation, setConfirmation] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);

    if (nouveauMotDePasse !== confirmation) {
      setErreur('Les mots de passe ne correspondent pas.');
      return;
    }

    if (nouveauMotDePasse.length < 12) {
      setErreur('Le mot de passe doit contenir au moins 12 caractères.');
      return;
    }

    if (!accessToken) {
      setErreur('Session expirée. Veuillez vous reconnecter.');
      return;
    }

    setEnCours(true);
    try {
      await changePassword(accessToken, ancienMotDePasse, nouveauMotDePasse);
      // After password change, log out so user re-authenticates with new password
      await logout();
      router.push('/connexion');
    } catch (err) {
      if (err instanceof ApiError) {
        setErreur(err.message);
      } else {
        setErreur('Une erreur inattendue est survenue. Veuillez réessayer.');
      }
    } finally {
      setEnCours(false);
    }
  }

  return (
    <main style={styles.main}>
      <div style={styles.card}>
        <h1 style={styles.title}>Changement de mot de passe</h1>
        {utilisateur?.changement_mdp_requis && (
          <p style={styles.avertissement}>
            Vous devez changer votre mot de passe avant de continuer.
          </p>
        )}

        <form onSubmit={handleSubmit} style={styles.form}>
          {erreur && (
            <div role="alert" style={styles.erreur}>
              {erreur}
            </div>
          )}

          <div style={styles.field}>
            <label htmlFor="ancienMotDePasse" style={styles.label}>
              Mot de passe actuel
            </label>
            <input
              id="ancienMotDePasse"
              type="password"
              autoComplete="current-password"
              required
              value={ancienMotDePasse}
              onChange={(e) => setAncienMotDePasse(e.target.value)}
              style={styles.input}
            />
          </div>

          <div style={styles.field}>
            <label htmlFor="nouveauMotDePasse" style={styles.label}>
              Nouveau mot de passe
            </label>
            <input
              id="nouveauMotDePasse"
              type="password"
              autoComplete="new-password"
              required
              minLength={12}
              value={nouveauMotDePasse}
              onChange={(e) => setNouveauMotDePasse(e.target.value)}
              style={styles.input}
            />
          </div>

          <div style={styles.field}>
            <label htmlFor="confirmation" style={styles.label}>
              Confirmer le nouveau mot de passe
            </label>
            <input
              id="confirmation"
              type="password"
              autoComplete="new-password"
              required
              minLength={12}
              value={confirmation}
              onChange={(e) => setConfirmation(e.target.value)}
              style={styles.input}
            />
          </div>

          <button type="submit" disabled={enCours} style={styles.button}>
            {enCours ? 'Modification en cours…' : 'Modifier le mot de passe'}
          </button>
        </form>
      </div>
    </main>
  );
}

const styles: Record<string, React.CSSProperties> = {
  main: {
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    minHeight: '100vh',
    backgroundColor: '#f5f5f5',
    fontFamily: 'system-ui, -apple-system, sans-serif',
  },
  card: {
    backgroundColor: '#fff',
    borderRadius: '8px',
    padding: '40px',
    boxShadow: '0 2px 8px rgba(0,0,0,0.1)',
    width: '100%',
    maxWidth: '440px',
  },
  title: {
    fontSize: '22px',
    fontWeight: 700,
    textAlign: 'center' as const,
    margin: '0 0 8px',
    color: '#1a7f5a',
  },
  avertissement: {
    fontSize: '14px',
    textAlign: 'center' as const,
    color: '#b45309',
    backgroundColor: '#fffbeb',
    border: '1px solid #fde68a',
    borderRadius: '6px',
    padding: '10px',
    margin: '0 0 16px',
  },
  form: {
    display: 'flex',
    flexDirection: 'column' as const,
    gap: '16px',
  },
  field: {
    display: 'flex',
    flexDirection: 'column' as const,
    gap: '4px',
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
    boxSizing: 'border-box' as const,
  },
  button: {
    padding: '12px',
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
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
};
