'use client';

import React, { useEffect, useState } from 'react';
import { useAuth } from '@/lib/auth-context';
import { useRouter } from 'next/navigation';
import UserManagement from '@/components/admin/UserManagement';
import KnowledgeBaseManagement from '@/components/admin/KnowledgeBaseManagement';
import ThresholdConfiguration from '@/components/admin/ThresholdConfiguration';
import EpidemioCategoryManagement from '@/components/admin/EpidemioCategoryManagement';
import RAMDataImport from '@/components/admin/RAMDataImport';
import AuditLogViewer from '@/components/admin/AuditLogViewer';

const TABS = [
  { key: 'utilisateurs', label: 'Utilisateurs' },
  { key: 'connaissances', label: 'Base de connaissances' },
  { key: 'seuils', label: 'Seuils' },
  { key: 'categories', label: 'Catégories épidémio.' },
  { key: 'ram', label: 'Données RAM' },
  { key: 'audit', label: 'Journaux d\'audit' },
] as const;

type TabKey = (typeof TABS)[number]['key'];

export default function AdministrationPage() {
  const { utilisateur, isLoading } = useAuth();
  const router = useRouter();
  const [activeTab, setActiveTab] = useState<TabKey>('utilisateurs');

  useEffect(() => {
    if (!isLoading && !utilisateur) {
      router.replace('/connexion');
    }
  }, [utilisateur, isLoading, router]);

  if (isLoading || !utilisateur) {
    return (
      <main style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh' }}>
        <p>Chargement…</p>
      </main>
    );
  }

  if (utilisateur.role !== 'administrateur') {
    return (
      <main style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', fontFamily: 'system-ui, -apple-system, sans-serif' }}>
        <div style={{ textAlign: 'center' }}>
          <h1 style={{ fontSize: '20px', color: '#dc2626' }}>Accès refusé</h1>
          <p style={{ color: '#6b7280' }}>Cette page est réservée aux administrateurs.</p>
        </div>
      </main>
    );
  }

  return (
    <main style={styles.main}>
      <header style={styles.header}>
        <h1 style={styles.title}>TropCare — Administration</h1>
        <span style={styles.userInfo}>{utilisateur.prenom} {utilisateur.nom}</span>
      </header>

      <nav style={styles.tabBar} role="tablist" aria-label="Sections d'administration">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            role="tab"
            aria-selected={activeTab === tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={activeTab === tab.key ? { ...styles.tab, ...styles.tabActive } : styles.tab}
          >
            {tab.label}
          </button>
        ))}
      </nav>

      <div role="tabpanel" style={styles.panel}>
        {activeTab === 'utilisateurs' && <UserManagement />}
        {activeTab === 'connaissances' && <KnowledgeBaseManagement />}
        {activeTab === 'seuils' && <ThresholdConfiguration />}
        {activeTab === 'categories' && <EpidemioCategoryManagement />}
        {activeTab === 'ram' && <RAMDataImport />}
        {activeTab === 'audit' && <AuditLogViewer />}
      </div>
    </main>
  );
}

const styles: Record<string, React.CSSProperties> = {
  main: {
    padding: '24px',
    fontFamily: 'system-ui, -apple-system, sans-serif',
    maxWidth: '1200px',
    margin: '0 auto',
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '24px',
  },
  title: {
    fontSize: '22px',
    color: '#1a7f5a',
    margin: 0,
  },
  userInfo: {
    fontSize: '14px',
    color: '#666',
  },
  tabBar: {
    display: 'flex',
    gap: '8px',
    borderBottom: '2px solid #e5e7eb',
    paddingBottom: '0',
    marginBottom: '24px',
    overflowX: 'auto',
    flexWrap: 'wrap' as const,
  },
  tab: {
    padding: '14px 20px',
    backgroundColor: 'transparent',
    color: '#6b7280',
    border: 'none',
    borderBottom: '3px solid transparent',
    fontSize: '15px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
    whiteSpace: 'nowrap' as const,
    marginBottom: '-2px',
  },
  tabActive: {
    color: '#1a7f5a',
    borderBottomColor: '#1a7f5a',
    fontWeight: 600,
  },
  panel: {
    minHeight: '200px',
  },
};
