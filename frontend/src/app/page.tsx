'use client';

import { useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useAuth } from '@/lib/auth-context';

export default function HomePage() {
  const { utilisateur, isLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (isLoading) return;
    if (!utilisateur) {
      router.replace('/connexion');
    } else if (utilisateur.changement_mdp_requis) {
      router.replace('/changement-mot-de-passe');
    } else {
      router.replace('/tableau-de-bord');
    }
  }, [utilisateur, isLoading, router]);

  return (
    <main style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh' }}>
      <p>Chargement…</p>
    </main>
  );
}
