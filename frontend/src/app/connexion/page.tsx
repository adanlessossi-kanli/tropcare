'use client';

import React, { FormEvent, useState } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';
import { ApiError } from '@/lib/api';

export default function ConnexionPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [motDePasse, setMotDePasse] = useState('');
  const [erreur, setErreur] = useState<string | null>(null);
  const [enCours, setEnCours] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErreur(null);
    setEnCours(true);
    try {
      const utilisateur = await login(email, motDePasse);
      if (utilisateur.changement_mdp_requis) {
        router.push('/changement-mot-de-passe');
      } else {
        router.push('/tableau-de-bord');
      }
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
        <h1 style={styles.title}>TropCare</h1>
        <p style={styles.subtitle}>Connexion à votre espace</p>

        <form onSubmit={handleSubmit} style={styles.form}>
          {erreur && (
            <div role="alert" style={styles.erreur}>
              {erreur}
            </div>
          )}

          <div style={styles.field}>
            <label htmlFor="email" style={styles.label}>
              Adresse e-mail
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              style={styles.input}
              placeholder="nom@etablissement.tg"
            />
          </div>

          <div style={styles.field}>
            <label htmlFor="motDePasse" style={styles.label}>
              Mot de passe
            </label>
            <input
              id="motDePasse"
              type="password"
              autoComplete="current-password"
              required
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
              style={styles.input}
            />
          </div>

          <button type="submit" disabled={enCours} style={styles.button}>
            {enCours ? 'Connexion en cours…' : 'Se connecter'}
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
    maxWidth: '400px',
  },
  title: {
    fontSize: '24px',
    fontWeight: 700,
    textAlign: 'center' as const,
    margin: '0 0 4px',
    color: '#1a7f5a',
  },
  subtitle: {
    fontSize: '14px',
    textAlign: 'center' as const,
    color: '#666',
    margin: '0 0 24px',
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
