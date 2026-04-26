'use client';

import React, { useRef, useState } from 'react';

interface ResultatAnalyse {
  id: string;
  typeAnalyse: string;
  description: string;
  resultats: unknown;
  statut: string;
  dateRealisation: string;
  enregistrePar: { nom: string; prenom: string };
  creeLe: string;
}

interface ObservationClinique {
  id: string;
  categorie: string;
  contenu: string;
  utilisateur: { nom: string; prenom: string };
  horodatage: string;
}

interface Recommandation {
  id: string;
  statut: string;
  creeLe: string;
  resultatTriage?: { niveauGravite: string; justification: string };
  diagnosticsDifferentiels?: { nom: string; scoreConfiance: number }[];
}

export interface PatientData {
  id: string;
  nom: string;
  prenom: string;
  dateNaissance: string;
  sexe: string;
  telephone?: string;
  adresse?: string;
  motifConsultation: string;
  dateAdmission: string;
  statutPriseEnCharge: string;
  resultatsAnalyses?: ResultatAnalyse[];
  observationsCliniques?: ObservationClinique[];
  recommandations?: Recommandation[];
}

interface PatientRecordProps {
  patient: PatientData;
}

const TABS = [
  { key: 'analyses', label: 'Résultats d\u2019analyses' },
  { key: 'observations', label: 'Observations cliniques' },
  { key: 'traitements', label: 'Historique traitements' },
] as const;

type TabKey = (typeof TABS)[number]['key'];

const STATUT_LABELS: Record<string, string> = {
  EN_ATTENTE: 'En attente',
  EN_TRAITEMENT: 'En traitement',
  SORTI_GUERISON: 'Sorti (guérison)',
  SORTI_CONTRE_AVIS: 'Sorti (contre avis)',
  TRANSFERE: 'Transféré',
  DECEDE: 'Décédé',
};

const TYPE_ANALYSE_LABELS: Record<string, string> = {
  BIOLOGIE: 'Biologie',
  IMAGERIE: 'Imagerie',
  MICROBIOLOGIE: 'Microbiologie',
};

const CATEGORIE_OBS_LABELS: Record<string, string> = {
  EXAMEN_PHYSIQUE: 'Examen physique',
  EVOLUTION: 'Évolution',
  NOTE_SUIVI: 'Note de suivi',
};

export default function PatientRecord({ patient }: PatientRecordProps) {
  const [activeTab, setActiveTab] = useState<TabKey>('analyses');
  const contentRef = useRef<HTMLDivElement>(null);
  const touchStartX = useRef<number | null>(null);

  const tabIndex = TABS.findIndex((t) => t.key === activeTab);

  function handleTouchStart(e: React.TouchEvent) {
    touchStartX.current = e.touches[0].clientX;
  }

  function handleTouchEnd(e: React.TouchEvent) {
    if (touchStartX.current === null) return;
    const diff = e.changedTouches[0].clientX - touchStartX.current;
    const threshold = 50;
    if (Math.abs(diff) > threshold) {
      if (diff < 0 && tabIndex < TABS.length - 1) {
        setActiveTab(TABS[tabIndex + 1].key);
      } else if (diff > 0 && tabIndex > 0) {
        setActiveTab(TABS[tabIndex - 1].key);
      }
    }
    touchStartX.current = null;
  }

  return (
    <div style={styles.container}>
      {/* Header */}
      <div style={styles.header}>
        <h2 style={styles.patientName}>
          {patient.prenom} {patient.nom}
        </h2>
        <span style={styles.badge}>
          {STATUT_LABELS[patient.statutPriseEnCharge] ?? patient.statutPriseEnCharge}
        </span>
      </div>

      {/* Demographics */}
      <div style={styles.infoGrid}>
        <div style={styles.infoItem}>
          <span style={styles.infoLabel}>Date de naissance</span>
          <span>{patient.dateNaissance}</span>
        </div>
        <div style={styles.infoItem}>
          <span style={styles.infoLabel}>Sexe</span>
          <span>{patient.sexe === 'M' ? 'Masculin' : 'Féminin'}</span>
        </div>
        {patient.telephone && (
          <div style={styles.infoItem}>
            <span style={styles.infoLabel}>Téléphone</span>
            <span>{patient.telephone}</span>
          </div>
        )}
        {patient.adresse && (
          <div style={styles.infoItem}>
            <span style={styles.infoLabel}>Adresse</span>
            <span>{patient.adresse}</span>
          </div>
        )}
        <div style={styles.infoItem}>
          <span style={styles.infoLabel}>Motif de consultation</span>
          <span>{patient.motifConsultation}</span>
        </div>
        <div style={styles.infoItem}>
          <span style={styles.infoLabel}>Date d&apos;admission</span>
          <span>{new Date(patient.dateAdmission).toLocaleDateString('fr-FR')}</span>
        </div>
      </div>

      {/* Tabs */}
      <div style={styles.tabBar} role="tablist">
        {TABS.map((tab) => (
          <button
            key={tab.key}
            role="tab"
            aria-selected={activeTab === tab.key}
            onClick={() => setActiveTab(tab.key)}
            style={{
              ...styles.tab,
              ...(activeTab === tab.key ? styles.tabActive : {}),
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Swipeable content */}
      <div
        ref={contentRef}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
        style={styles.tabContent}
        role="tabpanel"
      >
        {activeTab === 'analyses' && (
          <AnalysesTab resultats={patient.resultatsAnalyses ?? []} />
        )}
        {activeTab === 'observations' && (
          <ObservationsTab observations={patient.observationsCliniques ?? []} />
        )}
        {activeTab === 'traitements' && (
          <TraitementsTab recommandations={patient.recommandations ?? []} />
        )}
      </div>
    </div>
  );
}

function AnalysesTab({ resultats }: { resultats: ResultatAnalyse[] }) {
  if (resultats.length === 0) {
    return <p style={styles.empty}>Aucun résultat d&apos;analyse enregistré.</p>;
  }
  return (
    <div style={styles.list}>
      {resultats.map((r) => (
        <div key={r.id} style={styles.card}>
          <div style={styles.cardHeader}>
            <span style={styles.cardType}>
              {TYPE_ANALYSE_LABELS[r.typeAnalyse] ?? r.typeAnalyse}
            </span>
            <span style={styles.cardDate}>{r.dateRealisation}</span>
          </div>
          <p style={styles.cardBody}>{r.description}</p>
          <div style={styles.cardFooter}>
            <span>Statut : {r.statut === 'VALIDE' ? 'Validé' : 'En attente'}</span>
            <span>Par {r.enregistrePar.prenom} {r.enregistrePar.nom}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function ObservationsTab({ observations }: { observations: ObservationClinique[] }) {
  if (observations.length === 0) {
    return <p style={styles.empty}>Aucune observation clinique enregistrée.</p>;
  }
  return (
    <div style={styles.list}>
      {observations.map((o) => (
        <div key={o.id} style={styles.card}>
          <div style={styles.cardHeader}>
            <span style={styles.cardType}>
              {CATEGORIE_OBS_LABELS[o.categorie] ?? o.categorie}
            </span>
            <span style={styles.cardDate}>
              {new Date(o.horodatage).toLocaleString('fr-FR')}
            </span>
          </div>
          <p style={styles.cardBody}>{o.contenu}</p>
          <div style={styles.cardFooter}>
            <span>Par {o.utilisateur.prenom} {o.utilisateur.nom}</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function TraitementsTab({ recommandations }: { recommandations: Recommandation[] }) {
  const validees = recommandations.filter((r) => r.statut === 'VALIDEE');
  if (validees.length === 0) {
    return <p style={styles.empty}>Aucun traitement validé.</p>;
  }
  return (
    <div style={styles.list}>
      {validees.map((r) => (
        <div key={r.id} style={styles.card}>
          <div style={styles.cardHeader}>
            <span style={styles.cardType}>
              {r.resultatTriage?.niveauGravite ?? 'Recommandation'}
            </span>
            <span style={styles.cardDate}>
              {new Date(r.creeLe).toLocaleDateString('fr-FR')}
            </span>
          </div>
          {r.diagnosticsDifferentiels && r.diagnosticsDifferentiels.length > 0 && (
            <ul style={{ margin: '8px 0', paddingLeft: '20px' }}>
              {r.diagnosticsDifferentiels.map((d, i) => (
                <li key={i}>
                  {d.nom} (confiance : {(d.scoreConfiance * 100).toFixed(0)}%)
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    fontFamily: 'system-ui, -apple-system, sans-serif',
  },
  header: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '16px',
    flexWrap: 'wrap',
    gap: '8px',
  },
  patientName: {
    fontSize: '22px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: 0,
  },
  badge: {
    padding: '4px 12px',
    backgroundColor: '#e0f2fe',
    color: '#0369a1',
    borderRadius: '12px',
    fontSize: '13px',
    fontWeight: 500,
  },
  infoGrid: {
    display: 'grid',
    gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))',
    gap: '12px',
    marginBottom: '24px',
    padding: '16px',
    backgroundColor: '#f9fafb',
    borderRadius: '8px',
  },
  infoItem: {
    display: 'flex',
    flexDirection: 'column',
    gap: '2px',
    fontSize: '14px',
  },
  infoLabel: {
    fontSize: '12px',
    color: '#6b7280',
    fontWeight: 500,
    textTransform: 'uppercase',
    letterSpacing: '0.5px',
  },
  tabBar: {
    display: 'flex',
    gap: '8px',
    borderBottom: '2px solid #e5e7eb',
    marginBottom: '16px',
  },
  tab: {
    padding: '12px 16px',
    border: 'none',
    background: 'none',
    fontSize: '14px',
    fontWeight: 500,
    color: '#6b7280',
    cursor: 'pointer',
    borderBottom: '2px solid transparent',
    marginBottom: '-2px',
    minHeight: '48px',
    minWidth: '48px',
  },
  tabActive: {
    color: '#1a7f5a',
    borderBottomColor: '#1a7f5a',
  },
  tabContent: {
    minHeight: '200px',
    touchAction: 'pan-y',
  },
  empty: {
    color: '#9ca3af',
    fontStyle: 'italic',
    fontSize: '14px',
  },
  list: {
    display: 'flex',
    flexDirection: 'column',
    gap: '12px',
  },
  card: {
    padding: '16px',
    border: '1px solid #e5e7eb',
    borderRadius: '8px',
    backgroundColor: '#fff',
  },
  cardHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: '8px',
  },
  cardType: {
    fontSize: '13px',
    fontWeight: 600,
    color: '#374151',
  },
  cardDate: {
    fontSize: '12px',
    color: '#9ca3af',
  },
  cardBody: {
    fontSize: '14px',
    color: '#374151',
    margin: '0 0 8px',
    lineHeight: 1.5,
  },
  cardFooter: {
    display: 'flex',
    justifyContent: 'space-between',
    fontSize: '12px',
    color: '#9ca3af',
  },
};
