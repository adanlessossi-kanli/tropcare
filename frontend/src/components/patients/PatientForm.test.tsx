import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import React from 'react';

// Mock Apollo hooks
const mockCreerPatient = vi.fn();
const mockVerifierDoublons = vi.fn();

vi.mock('@apollo/client', () => ({
  gql: (strings: TemplateStringsArray) => strings.join(''),
  useMutation: () => [mockCreerPatient, { loading: false }],
  useLazyQuery: () => [mockVerifierDoublons, { loading: false }],
}));

vi.mock('@/graphql/patients', () => ({
  CREER_PATIENT: 'CREER_PATIENT',
  DOUBLONS_POTENTIELS: 'DOUBLONS_POTENTIELS',
}));

import PatientForm from './PatientForm';

describe('PatientForm', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockVerifierDoublons.mockResolvedValue({ data: { doublonsPotentiels: [] } });
    mockCreerPatient.mockResolvedValue({ data: { creerPatient: { id: '123' } } });
  });

  it('affiche les champs obligatoires', () => {
    render(<PatientForm />);
    expect(screen.getByLabelText('Nom *')).toBeInTheDocument();
    expect(screen.getByLabelText('Prénom *')).toBeInTheDocument();
    expect(screen.getByLabelText('Date de naissance *')).toBeInTheDocument();
    expect(screen.getByLabelText('Sexe *')).toBeInTheDocument();
    expect(screen.getByLabelText('Motif de consultation *')).toBeInTheDocument();
  });

  it('affiche les erreurs de validation quand les champs obligatoires sont vides', async () => {
    render(<PatientForm />);
    fireEvent.click(screen.getByRole('button', { name: /enregistrer le patient/i }));

    await waitFor(() => {
      expect(screen.getByText('Le nom est requis')).toBeInTheDocument();
      expect(screen.getByText('Le prénom est requis')).toBeInTheDocument();
      expect(screen.getByText('La date de naissance est requise')).toBeInTheDocument();
      expect(screen.getByText('Le sexe est requis')).toBeInTheDocument();
      expect(screen.getByText('Le motif de consultation est requis')).toBeInTheDocument();
    });

    expect(mockCreerPatient).not.toHaveBeenCalled();
  });

  it('utilise inputMode="numeric" pour le champ téléphone', () => {
    render(<PatientForm />);
    const tel = screen.getByLabelText('Téléphone');
    expect(tel).toHaveAttribute('inputMode', 'numeric');
  });

  it('utilise type="date" pour le champ date de naissance', () => {
    render(<PatientForm />);
    const dateInput = screen.getByLabelText('Date de naissance *');
    expect(dateInput).toHaveAttribute('type', 'date');
  });

  it('soumet le formulaire avec des données valides', async () => {
    const onSuccess = vi.fn();
    render(<PatientForm onSuccess={onSuccess} />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Nom *'), 'Koffi');
    await user.type(screen.getByLabelText('Prénom *'), 'Ama');
    fireEvent.change(screen.getByLabelText('Date de naissance *'), { target: { value: '1990-05-15' } });
    await user.selectOptions(screen.getByLabelText('Sexe *'), 'F');
    await user.type(screen.getByLabelText('Motif de consultation *'), 'Fièvre persistante');

    fireEvent.click(screen.getByRole('button', { name: /enregistrer le patient/i }));

    await waitFor(() => {
      expect(mockVerifierDoublons).toHaveBeenCalled();
    });
  });

  it('affiche un avertissement quand des doublons sont détectés', async () => {
    mockVerifierDoublons.mockResolvedValue({
      data: {
        doublonsPotentiels: [
          { id: 'dup1', nom: 'Koffi', prenom: 'Ama', dateNaissance: '1990-05-15', telephone: '+22890123456' },
        ],
      },
    });

    render(<PatientForm />);
    const user = userEvent.setup();

    await user.type(screen.getByLabelText('Nom *'), 'Koffi');
    await user.type(screen.getByLabelText('Prénom *'), 'Ama');
    fireEvent.change(screen.getByLabelText('Date de naissance *'), { target: { value: '1990-05-15' } });
    await user.selectOptions(screen.getByLabelText('Sexe *'), 'F');
    await user.type(screen.getByLabelText('Motif de consultation *'), 'Fièvre');

    fireEvent.click(screen.getByRole('button', { name: /enregistrer le patient/i }));

    await waitFor(() => {
      expect(screen.getByText(/doublons potentiels détectés/i)).toBeInTheDocument();
      expect(screen.getByText(/ama koffi/i)).toBeInTheDocument();
    });
  });

  it('les éléments interactifs ont une taille minimale de 48px', () => {
    render(<PatientForm />);
    const button = screen.getByRole('button', { name: /enregistrer le patient/i });
    const computedStyle = button.style;
    expect(computedStyle.minHeight).toBe('48px');
    expect(computedStyle.minWidth).toBe('48px');
  });
});
