import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MockedProvider, MockedResponse } from '@apollo/client/testing';
import { describe, it, expect, vi } from 'vitest';
import RecommendationView, { type RecommandationClinique } from './RecommendationView';
import { VALIDER_RECOMMANDATION, REJETER_RECOMMANDATION } from '@/graphql/pipeline';

const AI_WARNING_TEXT = "Cette recommandation constitue une aide à la décision clinique générée par intelligence artificielle. Elle ne remplace pas le jugement du professionnel de santé et ne constitue pas une prescription médicale.";

function makeReco(overrides: Partial<RecommandationClinique> = {}): RecommandationClinique {
  return {
    id: 'r1',
    resultatTriage: {
      niveauGravite: 'URGENCE_MODEREE',
      justification: 'Fièvre élevée avec signes de déshydratation',
      sourcesDocumentaires: [
        {
          documentId: 'd1',
          nomDocument: 'Guide OMS Paludisme',
          categorie: 'OMS',
          datePublication: '2023-01-15',
          scoreSimilarite: 0.89,
          extrait: 'En cas de fièvre élevée...',
        },
      ],
    },
    diagnosticsDifferentiels: [
      {
        nom: 'Paludisme à P. falciparum',
        scoreConfiance: 0.85,
        justification: 'Symptômes compatibles avec paludisme grave',
        sourcesDocumentaires: [],
      },
      {
        nom: 'Fièvre typhoïde',
        scoreConfiance: 0.45,
        justification: 'Fièvre prolongée',
        sourcesDocumentaires: [],
      },
    ],
    planTraitement: [
      {
        diagnostic: 'Paludisme à P. falciparum',
        medicaments: [
          { nom: 'Artéméther-Luméfantrine', disponibleCAME: true },
          { nom: 'Quinine IV', disponibleCAME: false, alternative: 'Artésunate IV' },
        ],
        posologie: '4 comprimés 2x/jour pendant 3 jours',
        duree: '3 jours',
        alertesResistance: [
          {
            antibiotique: 'Chloroquine',
            pathogene: 'P. falciparum',
            tauxResistance: 0.65,
            seuilResistance: 0.3,
            alternativeSuggeree: 'Artéméther-Luméfantrine',
          },
        ],
        sourcesDocumentaires: [],
      },
    ],
    sourcesDocumentaires: [],
    dateRAM: '2024-01-10',
    statut: 'EN_ATTENTE',
    valideePar: null,
    dateValidation: null,
    motifRejet: null,
    creeLe: '2024-06-01T10:00:00Z',
    ...overrides,
  };
}

function renderWithApollo(ui: React.ReactElement, mocks: MockedResponse[] = []) {
  return render(
    <MockedProvider mocks={mocks}>
      {ui}
    </MockedProvider>,
  );
}

describe('RecommendationView', () => {
  it('affiche l\'avertissement IA permanent', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    expect(screen.getByText(AI_WARNING_TEXT)).toBeInTheDocument();
  });

  it('affiche le résultat de triage avec le niveau de gravité', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    expect(screen.getByText('Résultat du triage')).toBeInTheDocument();
    expect(screen.getByText('Urgence modérée')).toBeInTheDocument();
    expect(screen.getByText('Fièvre élevée avec signes de déshydratation')).toBeInTheDocument();
  });

  it('affiche les diagnostics différentiels avec scores de confiance', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    expect(screen.getByText('Diagnostics différentiels')).toBeInTheDocument();
    // "Paludisme à P. falciparum" appears in both diagnostics and treatment sections
    expect(screen.getAllByText('Paludisme à P. falciparum').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('Confiance : 85%')).toBeInTheDocument();
    expect(screen.getByText('Fièvre typhoïde')).toBeInTheDocument();
    expect(screen.getByText('Confiance : 45%')).toBeInTheDocument();
  });

  it('affiche le plan de traitement avec médicaments et alertes', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    expect(screen.getByText('Plan de traitement')).toBeInTheDocument();
    // "Artéméther-Luméfantrine" appears in both medications and resistance alert
    expect(screen.getAllByText('Artéméther-Luméfantrine').length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText('CAME')).toBeInTheDocument();
    expect(screen.getByText(/Alternative : Artésunate IV/)).toBeInTheDocument();
    expect(screen.getByText(/Alertes de résistance/)).toBeInTheDocument();
    expect(screen.getByText(/Taux de résistance : 65%/)).toBeInTheDocument();
  });

  it('affiche les sources documentaires cliquables', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    const sourceLink = screen.getByText('Guide OMS Paludisme');
    expect(sourceLink.tagName).toBe('BUTTON');
    expect(screen.getByText(/Similarité : 89%/)).toBeInTheDocument();
  });

  it('affiche les boutons Valider et Rejeter pour une recommandation EN_ATTENTE', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    expect(screen.getByText('Valider la recommandation')).toBeInTheDocument();
    expect(screen.getByText('Rejeter la recommandation')).toBeInTheDocument();
  });

  it('n\'affiche pas les boutons pour une recommandation VALIDEE', () => {
    const reco = makeReco({
      statut: 'VALIDEE',
      valideePar: { id: 'u1', nom: 'Dupont', prenom: 'Jean' },
      dateValidation: '2024-06-01T12:00:00Z',
    });
    renderWithApollo(<RecommendationView recommandation={reco} />);
    expect(screen.queryByText('Valider la recommandation')).not.toBeInTheDocument();
    expect(screen.getByText(/Validée par Jean Dupont/)).toBeInTheDocument();
  });

  it('affiche le formulaire de motif de rejet au clic sur Rejeter', async () => {
    const user = userEvent.setup();
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);

    await user.click(screen.getByText('Rejeter la recommandation'));
    expect(screen.getByLabelText('Motif du rejet *')).toBeInTheDocument();
    expect(screen.getByText('Confirmer le rejet')).toBeInTheDocument();
  });

  it('exige un motif de rejet avant de confirmer', async () => {
    const user = userEvent.setup();
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);

    await user.click(screen.getByText('Rejeter la recommandation'));
    await user.click(screen.getByText('Confirmer le rejet'));

    expect(screen.getByText('Veuillez saisir un motif de rejet.')).toBeInTheDocument();
  });

  it('les boutons d\'action ont une taille minimale de 48px', () => {
    renderWithApollo(<RecommendationView recommandation={makeReco()} />);
    const validerBtn = screen.getByText('Valider la recommandation');
    expect(validerBtn.style.minHeight).toBe('48px');
    expect(validerBtn.style.minWidth).toBe('48px');
  });

  it('affiche les trois niveaux de gravité correctement', () => {
    const { rerender } = render(
      <MockedProvider mocks={[]}>
        <RecommendationView recommandation={makeReco({
          resultatTriage: {
            niveauGravite: 'URGENCE_CRITIQUE',
            justification: 'Critique',
            sourcesDocumentaires: [],
          },
        })} />
      </MockedProvider>,
    );
    expect(screen.getByText('Urgence critique')).toBeInTheDocument();

    rerender(
      <MockedProvider mocks={[]}>
        <RecommendationView recommandation={makeReco({
          resultatTriage: {
            niveauGravite: 'CONSULTATION_STANDARD',
            justification: 'Standard',
            sourcesDocumentaires: [],
          },
        })} />
      </MockedProvider>,
    );
    expect(screen.getByText('Consultation standard')).toBeInTheDocument();
  });
});
