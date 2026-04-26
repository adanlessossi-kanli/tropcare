import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MockedProvider, MockedResponse } from '@apollo/client/testing';
import { describe, it, expect, vi } from 'vitest';
import ConsultationPanel from './ConsultationPanel';
import { SOUMETTRE_CONSULTATION } from '@/graphql/pipeline';

function renderWithApollo(ui: React.ReactElement, mocks: MockedResponse[] = []) {
  return render(
    <MockedProvider mocks={mocks}>
      {ui}
    </MockedProvider>,
  );
}

describe('ConsultationPanel', () => {
  it('affiche le formulaire avec les champs requis', () => {
    renderWithApollo(<ConsultationPanel patientId="p1" />);
    expect(screen.getByText('Nouvelle consultation')).toBeInTheDocument();
    expect(screen.getByLabelText('Saisir un symptôme')).toBeInTheDocument();
    expect(screen.getByLabelText(/Température/)).toBeInTheDocument();
    expect(screen.getByText('Lancer la consultation IA')).toBeInTheDocument();
  });

  it('affiche une erreur si aucun symptôme n\'est saisi', async () => {
    renderWithApollo(<ConsultationPanel patientId="p1" />);
    fireEvent.click(screen.getByText('Lancer la consultation IA'));
    expect(await screen.findByText('Veuillez saisir au moins un symptôme.')).toBeInTheDocument();
  });

  it('permet d\'ajouter et supprimer des symptômes', async () => {
    const user = userEvent.setup();
    renderWithApollo(<ConsultationPanel patientId="p1" />);

    const input = screen.getByLabelText('Saisir un symptôme');
    await user.type(input, 'Fièvre');
    await user.click(screen.getByLabelText('Ajouter le symptôme'));

    expect(screen.getByText('Fièvre')).toBeInTheDocument();

    await user.click(screen.getByLabelText('Supprimer Fièvre'));
    expect(screen.queryByText('Fièvre')).not.toBeInTheDocument();
  });

  it('permet d\'ajouter un symptôme avec Entrée', async () => {
    const user = userEvent.setup();
    renderWithApollo(<ConsultationPanel patientId="p1" />);

    const input = screen.getByLabelText('Saisir un symptôme');
    await user.type(input, 'Céphalées{Enter}');

    expect(screen.getByText('Céphalées')).toBeInTheDocument();
  });

  it('permet d\'ajouter et supprimer des antécédents', async () => {
    const user = userEvent.setup();
    renderWithApollo(<ConsultationPanel patientId="p1" />);

    const input = screen.getByLabelText('Saisir un antécédent');
    await user.type(input, 'Diabète{Enter}');

    expect(screen.getByText('Diabète')).toBeInTheDocument();

    await user.click(screen.getByLabelText('Supprimer Diabète'));
    expect(screen.queryByText('Diabète')).not.toBeInTheDocument();
  });

  it('soumet la consultation et appelle onConsultationLancee', async () => {
    const onLancee = vi.fn();
    const mocks: MockedResponse[] = [
      {
        request: {
          query: SOUMETTRE_CONSULTATION,
          variables: {
            input: {
              patientId: 'p1',
              symptomes: ['Fièvre'],
              signesVitaux: { temperature: 39.5 },
              antecedents: undefined,
            },
          },
        },
        result: {
          data: {
            soumettreConsultation: {
              consultationId: 'c123',
              message: 'Pipeline lancé',
            },
          },
        },
      },
    ];

    const user = userEvent.setup();
    renderWithApollo(<ConsultationPanel patientId="p1" onConsultationLancee={onLancee} />, mocks);

    // Add symptom
    const symptomeInput = screen.getByLabelText('Saisir un symptôme');
    await user.type(symptomeInput, 'Fièvre{Enter}');

    // Fill temperature
    const tempInput = screen.getByLabelText(/Température/);
    await user.type(tempInput, '39.5');

    // Submit
    await user.click(screen.getByText('Lancer la consultation IA'));

    await waitFor(() => {
      expect(onLancee).toHaveBeenCalledWith('c123');
    });
  });

  it('les éléments interactifs ont une taille minimale de 48px', () => {
    renderWithApollo(<ConsultationPanel patientId="p1" />);
    const submitBtn = screen.getByText('Lancer la consultation IA');
    const computedStyle = submitBtn.style;
    expect(computedStyle.minHeight).toBe('48px');
    expect(computedStyle.minWidth).toBe('48px');
  });
});
