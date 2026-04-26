import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import React from 'react';

const mockRechercher = vi.fn();
let mockOnCompleted: ((data: unknown) => void) | undefined;

vi.mock('@apollo/client', () => ({
  gql: (strings: TemplateStringsArray) => strings.join(''),
  useLazyQuery: (_query: unknown, options?: { onCompleted?: (data: unknown) => void }) => {
    mockOnCompleted = options?.onCompleted;
    return [mockRechercher, { loading: false }];
  },
}));

vi.mock('@/graphql/patients', () => ({
  RECHERCHER_PATIENTS: 'RECHERCHER_PATIENTS',
}));

import PatientSearch from './PatientSearch';

describe('PatientSearch', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it('affiche le champ de recherche et le bouton', () => {
    render(<PatientSearch />);
    expect(screen.getByPlaceholderText(/rechercher par nom/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /rechercher/i })).toBeInTheDocument();
  });

  it('lance la recherche à la soumission du formulaire', async () => {
    render(<PatientSearch />);
    const user = userEvent.setup();

    await user.type(screen.getByPlaceholderText(/rechercher/i), 'Koffi');
    fireEvent.click(screen.getByRole('button', { name: /rechercher/i }));

    expect(mockRechercher).toHaveBeenCalledWith({
      variables: { terme: 'Koffi', first: 20 },
    });
  });

  it('ne lance pas la recherche si le terme est vide', () => {
    render(<PatientSearch />);
    fireEvent.click(screen.getByRole('button', { name: /rechercher/i }));
    expect(mockRechercher).not.toHaveBeenCalled();
  });

  it('affiche les résultats de recherche', async () => {
    const onSelect = vi.fn();
    render(<PatientSearch onSelect={onSelect} />);
    const user = userEvent.setup();

    await user.type(screen.getByPlaceholderText(/rechercher/i), 'Koffi');
    fireEvent.click(screen.getByRole('button', { name: /rechercher/i }));

    // Simulate the onCompleted callback
    mockOnCompleted?.({
      rechercherPatients: {
        edges: [
          {
            node: {
              id: 'p1',
              nom: 'Koffi',
              prenom: 'Ama',
              dateNaissance: '1990-05-15',
              sexe: 'F',
              telephone: '+22890123456',
              statutPriseEnCharge: 'EN_TRAITEMENT',
              motifConsultation: 'Fièvre',
            },
          },
        ],
        totalCount: 1,
      },
    });

    await waitFor(() => {
      expect(screen.getByText('1 résultat trouvé')).toBeInTheDocument();
      expect(screen.getByText('Ama Koffi')).toBeInTheDocument();
    });
  });

  it('appelle onSelect quand un patient est cliqué', async () => {
    const onSelect = vi.fn();
    render(<PatientSearch onSelect={onSelect} />);
    const user = userEvent.setup();

    await user.type(screen.getByPlaceholderText(/rechercher/i), 'Koffi');
    fireEvent.click(screen.getByRole('button', { name: /rechercher/i }));

    mockOnCompleted?.({
      rechercherPatients: {
        edges: [
          {
            node: {
              id: 'p1',
              nom: 'Koffi',
              prenom: 'Ama',
              dateNaissance: '1990-05-15',
              sexe: 'F',
              statutPriseEnCharge: 'EN_TRAITEMENT',
              motifConsultation: 'Fièvre',
            },
          },
        ],
        totalCount: 1,
      },
    });

    await waitFor(() => {
      fireEvent.click(screen.getByText('Ama Koffi'));
    });

    expect(onSelect).toHaveBeenCalledWith('p1');
  });

  it('les éléments interactifs ont une taille minimale de 48px', () => {
    render(<PatientSearch />);
    const button = screen.getByRole('button', { name: /rechercher/i });
    expect(button.style.minHeight).toBe('48px');
    expect(button.style.minWidth).toBe('48px');
  });
});
