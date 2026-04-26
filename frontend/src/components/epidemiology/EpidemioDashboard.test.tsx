import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { MockedProvider, MockedResponse } from '@apollo/client/testing';
import { describe, it, expect } from 'vitest';
import EpidemioDashboard from './EpidemioDashboard';
import { STATISTIQUES_EPIDEMIO } from '@/graphql/epidemiology';

function makeMock(stats: Array<{ categorie: { id: string; nom: string; active: boolean }; nombreCas: number; periode: string }>): MockedResponse[] {
  return [
    {
      request: {
        query: STATISTIQUES_EPIDEMIO,
      },
      variableMatcher: () => true,
      result: {
        data: {
          statistiquesEpidemio: stats.map((s) => ({
            __typename: 'StatistiqueEpidemio',
            ...s,
            categorie: { __typename: 'CategorieEpidemio', ...s.categorie },
          })),
        },
      },
    },
  ];
}

function renderWithApollo(mocks: MockedResponse[] = []) {
  return render(
    <MockedProvider mocks={mocks}>
      <EpidemioDashboard />
    </MockedProvider>,
  );
}

describe('EpidemioDashboard', () => {
  it('affiche le titre du tableau de bord', () => {
    renderWithApollo(makeMock([]));
    expect(screen.getByText('Tableau de bord épidémiologique')).toBeInTheDocument();
  });

  it('affiche les champs de sélection de période', () => {
    renderWithApollo(makeMock([]));
    expect(screen.getByLabelText('Date de début')).toBeInTheDocument();
    expect(screen.getByLabelText('Date de fin')).toBeInTheDocument();
    expect(screen.getByText('Rechercher')).toBeInTheDocument();
  });

  it('affiche un message de chargement', () => {
    renderWithApollo(makeMock([]));
    expect(screen.getByText('Chargement des statistiques…')).toBeInTheDocument();
  });

  it('affiche les statistiques par catégorie après chargement', async () => {
    const stats = [
      { categorie: { id: '1', nom: 'Paludisme', active: true }, nombreCas: 42, periode: '2024-S01' },
      { categorie: { id: '2', nom: 'Choléra', active: true }, nombreCas: 8, periode: '2024-S01' },
    ];
    renderWithApollo(makeMock(stats));

    await waitFor(() => {
      expect(screen.getByText('Paludisme')).toBeInTheDocument();
    });
    expect(screen.getByText('42')).toBeInTheDocument();
    expect(screen.getByText('Choléra')).toBeInTheDocument();
    expect(screen.getByText('8')).toBeInTheDocument();
  });

  it('affiche le total des cas', async () => {
    const stats = [
      { categorie: { id: '1', nom: 'Paludisme', active: true }, nombreCas: 30, periode: '2024-S01' },
      { categorie: { id: '2', nom: 'Dengue', active: true }, nombreCas: 20, periode: '2024-S01' },
    ];
    renderWithApollo(makeMock(stats));

    await waitFor(() => {
      expect(screen.getByText('50')).toBeInTheDocument();
    });
  });

  it('affiche un message quand aucune donnée', async () => {
    renderWithApollo(makeMock([]));

    await waitFor(() => {
      expect(screen.getByText('Aucune donnée pour la période sélectionnée.')).toBeInTheDocument();
    });
  });

  it('le bouton Rechercher a une taille minimale de 48px', () => {
    renderWithApollo(makeMock([]));
    const btn = screen.getByText('Rechercher');
    expect(btn.style.minHeight).toBe('48px');
    expect(btn.style.minWidth).toBe('48px');
  });

  it('les champs de date ont une taille minimale de 48px', () => {
    renderWithApollo(makeMock([]));
    const dateDebut = screen.getByLabelText('Date de début');
    expect(dateDebut.style.minHeight).toBe('48px');
  });
});
