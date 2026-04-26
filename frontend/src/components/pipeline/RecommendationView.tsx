'use client';

import React, { useState } from 'react';
import { useMutation } from '@apollo/client';
import { VALIDER_RECOMMANDATION, REJETER_RECOMMANDATION } from '@/graphql/pipeline';

// --- Types ---

interface SourceDocumentaire {
  documentId: string;
  nomDocument: string;
  categorie: string;
  datePublication?: string;
  scoreSimilarite: number;
  extrait: string;
}

interface ResultatTriage {
  niveauGravite: 'URGENCE_CRITIQUE' | 'URGENCE_MODEREE' | 'CONSULTATION_STANDARD';
  justification: string;
  sourcesDocumentaires: SourceDocumentaire[];
}

interface DiagnosticDifferentiel {
  nom: string;
  scoreConfiance: number;
  justification: string;
  sourcesDocumentaires: SourceDocumentaire[];
}

interface Medicament {
  nom: string;
  disponibleCAME: boolean;
  alternative?: string;
}

interface AlerteResistance {
  antibiotique: string;
  pathogene: string;
  tauxResistance: number;
  seuilResistance: number;
  alternativeSuggeree: string;
}

interface PlanTraitement {
  diagnostic: string;
  medicaments: Medicament[];
  posologie: string;
  duree: string;
  alertesResistance: AlerteResistance[];
  sourcesDocumentaires: SourceDocumentaire[];
}

export interface RecommandationClinique {
  id: string;
  resultatTriage: ResultatTriage;
  diagnosticsDifferentiels: DiagnosticDifferentiel[];
  planTraitement: PlanTraitement[];
  sourcesDocumentaires: SourceDocumentaire[];
  dateRAM: string;
  statut: 'EN_ATTENTE' | 'VALIDEE' | 'REJETEE';
  valideePar?: { id: string; nom: string; prenom: string } | null;
  dateValidation?: string | null;
  motifRejet?: string | null;
  creeLe: string;
}

interface RecommendationViewProps {
  recommandation: RecommandationClinique;
  onActionComplete?: () => void;
}

const AI_WARNING = "Cette recommandation constitue une aide à la décision clinique générée par intelligence artificielle. Elle ne remplace pas le jugement du professionnel de santé et ne constitue pas une prescription médicale.";

const GRAVITE_LABELS: Record<string, { label: string; color: string; bg: string }> = {
  URGENCE_CRITIQUE: { label: 'Urgence critique', color: '#991b1b', bg: '#fef2f2' },
  URGENCE_MODEREE: { label: 'Urgence modérée', color: '#92400e', bg: '#fffbeb' },
  CONSULTATION_STANDARD: { label: 'Consultation standard', color: '#065f46', bg: '#ecfdf5' },
};

function SourcesList({ sources }: { sources: SourceDocumentaire[] }) {
  if (sources.length === 0) return null;
  return (
    <div style={styles.sourcesContainer}>
      <p style={styles.sourcesTitle}>Sources documentaires :</p>
      <ul style={styles.sourcesList}>
        {sources.map((src, i) => (
          <li key={`${src.documentId}-${i}`} style={styles.sourceItem}>
            <button
              type="button"
              onClick={() => {/* Could open document detail */}}
              style={styles.sourceLink}
              title={`${src.nomDocument} — ${src.categorie}`}
            >
              {src.nomDocument}
            </button>
            <span style={styles.sourceMeta}>
              {src.categorie}
              {src.datePublication ? ` · ${src.datePublication}` : ''}
              {' · '}Similarité : {(src.scoreSimilarite * 100).toFixed(0)}%
            </span>
            {src.extrait && (
              <p style={styles.sourceExtrait}>« {src.extrait} »</p>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function RecommendationView({ recommandation, onActionComplete }: RecommendationViewProps) {
  const [motifRejet, setMotifRejet] = useState('');
  const [showRejetForm, setShowRejetForm] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const [valider, { loading: validationEnCours }] = useMutation(VALIDER_RECOMMANDATION);
  const [rejeter, { loading: rejetEnCours }] = useMutation(REJETER_RECOMMANDATION);

  const enCours = validationEnCours || rejetEnCours;
  const { resultatTriage, diagnosticsDifferentiels, planTraitement } = recommandation;
  const graviteInfo = GRAVITE_LABELS[resultatTriage.niveauGravite] || GRAVITE_LABELS.CONSULTATION_STANDARD;

  async function handleValider() {
    setErreur(null);
    try {
      await valider({ variables: { id: recommandation.id } });
      onActionComplete?.();
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : 'Erreur lors de la validation');
    }
  }

  async function handleRejeter() {
    setErreur(null);
    if (!motifRejet.trim()) {
      setErreur('Veuillez saisir un motif de rejet.');
      return;
    }
    try {
      await rejeter({ variables: { id: recommandation.id, motif: motifRejet.trim() } });
      setShowRejetForm(false);
      setMotifRejet('');
      onActionComplete?.();
    } catch (err: unknown) {
      setErreur(err instanceof Error ? err.message : 'Erreur lors du rejet');
    }
  }

  return (
    <div style={styles.container}>
      {/* AI Warning — permanent */}
      <div role="alert" style={styles.aiWarning}>
        <span style={styles.aiWarningIcon} aria-hidden="true">⚠</span>
        <p style={styles.aiWarningText}>{AI_WARNING}</p>
      </div>

      {/* Statut */}
      {recommandation.statut !== 'EN_ATTENTE' && (
        <div style={{
          ...styles.statutBanner,
          backgroundColor: recommandation.statut === 'VALIDEE' ? '#ecfdf5' : '#fef2f2',
          borderColor: recommandation.statut === 'VALIDEE' ? '#a7f3d0' : '#fecaca',
          color: recommandation.statut === 'VALIDEE' ? '#065f46' : '#991b1b',
        }}>
          {recommandation.statut === 'VALIDEE'
            ? `✓ Validée par ${recommandation.valideePar?.prenom ?? ''} ${recommandation.valideePar?.nom ?? ''} le ${recommandation.dateValidation ?? ''}`
            : `✗ Rejetée — Motif : ${recommandation.motifRejet ?? 'Non spécifié'}`
          }
        </div>
      )}

      {erreur && (
        <div role="alert" style={styles.erreur}>{erreur}</div>
      )}

      {/* Section Triage */}
      <section style={styles.section}>
        <h3 style={styles.sectionTitle}>Résultat du triage</h3>
        <div style={{ ...styles.graviteBadge, backgroundColor: graviteInfo.bg, color: graviteInfo.color }}>
          {graviteInfo.label}
        </div>
        <p style={styles.justification}>{resultatTriage.justification}</p>
        <SourcesList sources={resultatTriage.sourcesDocumentaires} />
      </section>

      {/* Section Diagnostics différentiels */}
      <section style={styles.section}>
        <h3 style={styles.sectionTitle}>Diagnostics différentiels</h3>
        {diagnosticsDifferentiels.length === 0 ? (
          <p style={styles.emptyText}>Aucun diagnostic différentiel retenu.</p>
        ) : (
          <div style={styles.diagList}>
            {diagnosticsDifferentiels.map((diag, i) => (
              <div key={i} style={styles.diagCard}>
                <div style={styles.diagHeader}>
                  <span style={styles.diagNom}>{diag.nom}</span>
                  <span style={styles.diagScore}>
                    Confiance : {(diag.scoreConfiance * 100).toFixed(0)}%
                  </span>
                </div>
                <p style={styles.diagJustification}>{diag.justification}</p>
                <SourcesList sources={diag.sourcesDocumentaires} />
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Section Plan de traitement */}
      <section style={styles.section}>
        <h3 style={styles.sectionTitle}>Plan de traitement</h3>
        {planTraitement.length === 0 ? (
          <p style={styles.emptyText}>Aucun plan de traitement proposé.</p>
        ) : (
          <div style={styles.diagList}>
            {planTraitement.map((plan, i) => (
              <div key={i} style={styles.traitementCard}>
                <h4 style={styles.traitementDiag}>{plan.diagnostic}</h4>

                <div style={styles.traitementDetail}>
                  <span style={styles.detailLabel}>Posologie :</span> {plan.posologie}
                </div>
                <div style={styles.traitementDetail}>
                  <span style={styles.detailLabel}>Durée :</span> {plan.duree}
                </div>

                {plan.medicaments.length > 0 && (
                  <div style={styles.medsContainer}>
                    <p style={styles.detailLabel}>Médicaments :</p>
                    <ul style={styles.medsList}>
                      {plan.medicaments.map((med, j) => (
                        <li key={j} style={styles.medItem}>
                          {med.nom}
                          {med.disponibleCAME && (
                            <span style={styles.cameBadge}>CAME</span>
                          )}
                          {!med.disponibleCAME && med.alternative && (
                            <span style={styles.altText}>Alternative : {med.alternative}</span>
                          )}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {plan.alertesResistance.length > 0 && (
                  <div style={styles.alertesContainer}>
                    <p style={styles.alerteTitle}>⚠ Alertes de résistance antimicrobienne :</p>
                    {plan.alertesResistance.map((alerte, j) => (
                      <div key={j} style={styles.alerteItem}>
                        <p>
                          <strong>{alerte.antibiotique}</strong> vs <em>{alerte.pathogene}</em> —
                          Taux de résistance : {(alerte.tauxResistance * 100).toFixed(0)}%
                          (seuil : {(alerte.seuilResistance * 100).toFixed(0)}%)
                        </p>
                        <p>Alternative suggérée : <strong>{alerte.alternativeSuggeree}</strong></p>
                      </div>
                    ))}
                  </div>
                )}

                <SourcesList sources={plan.sourcesDocumentaires} />
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Date RAM */}
      <p style={styles.dateRam}>
        Données de résistance antimicrobienne utilisées en date du : {recommandation.dateRAM}
      </p>

      {/* Sources globales */}
      {recommandation.sourcesDocumentaires.length > 0 && (
        <section style={styles.section}>
          <h3 style={styles.sectionTitle}>Sources documentaires globales</h3>
          <SourcesList sources={recommandation.sourcesDocumentaires} />
        </section>
      )}

      {/* Actions Valider / Rejeter */}
      {recommandation.statut === 'EN_ATTENTE' && (
        <div style={styles.actionsContainer}>
          {showRejetForm ? (
            <div style={styles.rejetForm}>
              <label htmlFor="rv-motif-rejet" style={styles.rejetLabel}>
                Motif du rejet *
              </label>
              <textarea
                id="rv-motif-rejet"
                value={motifRejet}
                onChange={(e) => setMotifRejet(e.target.value)}
                placeholder="Saisissez le motif du rejet…"
                style={styles.rejetTextarea}
                aria-required="true"
              />
              <div style={styles.rejetActions}>
                <button
                  type="button"
                  onClick={handleRejeter}
                  disabled={enCours}
                  style={styles.btnDanger}
                >
                  {rejetEnCours ? 'Rejet en cours…' : 'Confirmer le rejet'}
                </button>
                <button
                  type="button"
                  onClick={() => { setShowRejetForm(false); setMotifRejet(''); setErreur(null); }}
                  style={styles.btnSecondary}
                >
                  Annuler
                </button>
              </div>
            </div>
          ) : (
            <div style={styles.actionButtons}>
              <button
                type="button"
                onClick={handleValider}
                disabled={enCours}
                style={styles.btnPrimary}
              >
                {validationEnCours ? 'Validation…' : 'Valider la recommandation'}
              </button>
              <button
                type="button"
                onClick={() => setShowRejetForm(true)}
                disabled={enCours}
                style={styles.btnDanger}
              >
                Rejeter la recommandation
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

const styles: Record<string, React.CSSProperties> = {
  container: {
    display: 'flex',
    flexDirection: 'column',
    gap: '20px',
  },
  aiWarning: {
    display: 'flex',
    gap: '12px',
    padding: '16px',
    backgroundColor: '#fffbeb',
    border: '2px solid #f59e0b',
    borderRadius: '8px',
    alignItems: 'flex-start',
  },
  aiWarningIcon: {
    fontSize: '24px',
    flexShrink: 0,
    lineHeight: 1,
  },
  aiWarningText: {
    margin: 0,
    fontSize: '14px',
    color: '#92400e',
    fontWeight: 500,
    lineHeight: '1.5',
  },
  statutBanner: {
    padding: '12px 16px',
    borderRadius: '6px',
    fontSize: '14px',
    fontWeight: 500,
    border: '1px solid',
  },
  erreur: {
    padding: '12px',
    backgroundColor: '#fef2f2',
    color: '#b91c1c',
    borderRadius: '6px',
    fontSize: '14px',
    border: '1px solid #fecaca',
  },
  section: {
    padding: '16px',
    backgroundColor: '#fff',
    borderRadius: '8px',
    border: '1px solid #e5e7eb',
  },
  sectionTitle: {
    fontSize: '16px',
    fontWeight: 600,
    color: '#1a7f5a',
    margin: '0 0 12px',
  },
  graviteBadge: {
    display: 'inline-block',
    padding: '6px 14px',
    borderRadius: '16px',
    fontSize: '14px',
    fontWeight: 600,
    marginBottom: '8px',
  },
  justification: {
    fontSize: '14px',
    color: '#333',
    lineHeight: '1.6',
    margin: '8px 0 0',
  },
  emptyText: {
    fontSize: '14px',
    color: '#9ca3af',
    fontStyle: 'italic' as const,
  },
  diagList: {
    display: 'flex',
    flexDirection: 'column',
    gap: '12px',
  },
  diagCard: {
    padding: '14px',
    backgroundColor: '#f9fafb',
    borderRadius: '6px',
    border: '1px solid #e5e7eb',
  },
  diagHeader: {
    display: 'flex',
    justifyContent: 'space-between',
    alignItems: 'center',
    flexWrap: 'wrap' as const,
    gap: '8px',
    marginBottom: '8px',
  },
  diagNom: {
    fontSize: '15px',
    fontWeight: 600,
    color: '#333',
  },
  diagScore: {
    fontSize: '13px',
    color: '#1a7f5a',
    fontWeight: 500,
    backgroundColor: '#ecfdf5',
    padding: '4px 10px',
    borderRadius: '12px',
  },
  diagJustification: {
    fontSize: '14px',
    color: '#555',
    lineHeight: '1.5',
    margin: '0 0 8px',
  },
  traitementCard: {
    padding: '14px',
    backgroundColor: '#f9fafb',
    borderRadius: '6px',
    border: '1px solid #e5e7eb',
  },
  traitementDiag: {
    fontSize: '15px',
    fontWeight: 600,
    color: '#333',
    margin: '0 0 10px',
  },
  traitementDetail: {
    fontSize: '14px',
    color: '#555',
    marginBottom: '4px',
  },
  detailLabel: {
    fontWeight: 600,
    color: '#333',
    fontSize: '14px',
  },
  medsContainer: {
    marginTop: '10px',
  },
  medsList: {
    margin: '4px 0 0',
    paddingLeft: '20px',
  },
  medItem: {
    fontSize: '14px',
    color: '#333',
    marginBottom: '4px',
    display: 'flex',
    alignItems: 'center',
    gap: '8px',
    flexWrap: 'wrap' as const,
  },
  cameBadge: {
    fontSize: '11px',
    fontWeight: 600,
    color: '#065f46',
    backgroundColor: '#d1fae5',
    padding: '2px 8px',
    borderRadius: '10px',
  },
  altText: {
    fontSize: '13px',
    color: '#92400e',
    fontStyle: 'italic' as const,
  },
  alertesContainer: {
    marginTop: '12px',
    padding: '12px',
    backgroundColor: '#fef2f2',
    borderRadius: '6px',
    border: '1px solid #fecaca',
  },
  alerteTitle: {
    fontSize: '14px',
    fontWeight: 600,
    color: '#991b1b',
    margin: '0 0 8px',
  },
  alerteItem: {
    fontSize: '13px',
    color: '#7f1d1d',
    marginBottom: '8px',
  },
  sourcesContainer: {
    marginTop: '10px',
    paddingTop: '10px',
    borderTop: '1px solid #e5e7eb',
  },
  sourcesTitle: {
    fontSize: '13px',
    fontWeight: 600,
    color: '#6b7280',
    margin: '0 0 6px',
  },
  sourcesList: {
    margin: 0,
    padding: 0,
    listStyle: 'none',
  },
  sourceItem: {
    marginBottom: '8px',
  },
  sourceLink: {
    background: 'none',
    border: 'none',
    color: '#1a7f5a',
    fontSize: '14px',
    fontWeight: 500,
    cursor: 'pointer',
    textDecoration: 'underline',
    padding: '4px 0',
    minHeight: '48px',
    minWidth: '48px',
    display: 'inline-flex',
    alignItems: 'center',
  },
  sourceMeta: {
    display: 'block',
    fontSize: '12px',
    color: '#9ca3af',
  },
  sourceExtrait: {
    fontSize: '13px',
    color: '#6b7280',
    fontStyle: 'italic' as const,
    margin: '4px 0 0',
    lineHeight: '1.4',
  },
  dateRam: {
    fontSize: '13px',
    color: '#6b7280',
    fontStyle: 'italic' as const,
  },
  actionsContainer: {
    paddingTop: '16px',
    borderTop: '2px solid #e5e7eb',
  },
  actionButtons: {
    display: 'flex',
    gap: '12px',
    flexWrap: 'wrap' as const,
  },
  rejetForm: {
    display: 'flex',
    flexDirection: 'column',
    gap: '10px',
  },
  rejetLabel: {
    fontSize: '14px',
    fontWeight: 600,
    color: '#333',
  },
  rejetTextarea: {
    padding: '12px',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    minHeight: '80px',
    resize: 'vertical' as const,
    boxSizing: 'border-box' as const,
  },
  rejetActions: {
    display: 'flex',
    gap: '12px',
    flexWrap: 'wrap' as const,
  },
  btnPrimary: {
    padding: '14px 28px',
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
  btnDanger: {
    padding: '14px 28px',
    backgroundColor: '#b91c1c',
    color: '#fff',
    border: 'none',
    borderRadius: '6px',
    fontSize: '16px',
    fontWeight: 600,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
  btnSecondary: {
    padding: '14px 28px',
    backgroundColor: '#fff',
    color: '#333',
    border: '1px solid #ccc',
    borderRadius: '6px',
    fontSize: '16px',
    fontWeight: 500,
    cursor: 'pointer',
    minHeight: '48px',
    minWidth: '48px',
  },
};
