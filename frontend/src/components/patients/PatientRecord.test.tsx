import { describe, it, expect } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import React from 'react';
import PatientRecord, { type PatientData } from './PatientRecord';

const mockPatient: PatientData = {
  id: 'p1',
  nom: 'Koffi',
  prenom: 'Ama',
  dateNaissance: '1990-05-15',
  sexe: 'F',
  telephone: '+22890123456',
  adresse: 'Lomé, Togo',
  motifConsultation: 'Fièvre persistante',
  dateAdmission: '2024-01-10T08:00:00Z',
  statutPriseEnCharge: 'EN_TRAITEMENT',
  resultatsAnalyses: [
    {
      id: 'ra1',
      typeAnalyse: 'BIOLOGIE',
      description: 'Numération formule sanguine',
      resultats: {},
      statut: 'VALIDE',
      dateRealisation: '2024-01-10',
      enregistrePar: { nom: 'Dupont', prenom: 'Jean' },
      creeLe: '2024-01-10T09:00:00Z',
    },
  ],
  observationsCliniques: [
    {
      id: 'oc1',
      categorie: 'EXAMEN_PHYSIQUE',
      contenu: 'Température 39.2°C, tachycardie',
      utilisateur: { nom: 'Dupont', prenom: 'Jean' },
      horodatage: '2024-01-10T08:30:00Z',
    },
  ],
  recommandations: [
    {
      id: 'rec1',
      statut: 'VALIDEE',
      creeLe: '2024-01-10T10:00:00Z',
      resultatTriage: { niveauGravite: 'URGENCE_MODEREE', justification: 'Fièvre élevée' },
      diagnosticsDifferentiels: [{ nom: 'Paludisme', scoreConfiance: 0.85 }],
    },
  ],
};

describe('PatientRecord', () => {
  it('affiche le nom et le statut du patient', () => {
    render(<PatientRecord patient={mockPatient} />);
    expect(screen.getByText('Ama Koffi')).toBeInTheDocument();
    expect(screen.getByText('En traitement')).toBeInTheDocument();
  });

  it('affiche les informations démographiques', () => {
    render(<PatientRecord patient={mockPatient} />);
    expect(screen.getByText('1990-05-15')).toBeInTheDocument();
    expect(screen.getByText('Féminin')).toBeInTheDocument();
    expect(screen.getByText('+22890123456')).toBeInTheDocument();
    expect(screen.getByText('Fièvre persistante')).toBeInTheDocument();
  });

  it('affiche les onglets de navigation', () => {
    render(<PatientRecord patient={mockPatient} />);
    expect(screen.getByRole('tab', { name: /résultats d.analyses/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /observations cliniques/i })).toBeInTheDocument();
    expect(screen.getByRole('tab', { name: /historique traitements/i })).toBeInTheDocument();
  });

  it('affiche les résultats d\'analyses par défaut', () => {
    render(<PatientRecord patient={mockPatient} />);
    expect(screen.getByText('Numération formule sanguine')).toBeInTheDocument();
    expect(screen.getByText('Biologie')).toBeInTheDocument();
  });

  it('bascule vers les observations cliniques', () => {
    render(<PatientRecord patient={mockPatient} />);
    fireEvent.click(screen.getByRole('tab', { name: /observations cliniques/i }));
    expect(screen.getByText(/température 39.2/i)).toBeInTheDocument();
    expect(screen.getByText('Examen physique')).toBeInTheDocument();
  });

  it('bascule vers l\'historique des traitements', () => {
    render(<PatientRecord patient={mockPatient} />);
    fireEvent.click(screen.getByRole('tab', { name: /historique traitements/i }));
    expect(screen.getByText(/paludisme/i)).toBeInTheDocument();
    expect(screen.getByText(/85%/)).toBeInTheDocument();
  });

  it('gère le swipe horizontal pour changer d\'onglet', () => {
    render(<PatientRecord patient={mockPatient} />);
    const tabPanel = screen.getByRole('tabpanel');

    // Simulate swipe left (next tab)
    fireEvent.touchStart(tabPanel, { touches: [{ clientX: 300 }] });
    fireEvent.touchEnd(tabPanel, { changedTouches: [{ clientX: 100 }] });

    // Should now show observations
    expect(screen.getByText(/température 39.2/i)).toBeInTheDocument();
  });

  it('affiche un message vide quand il n\'y a pas de données', () => {
    const emptyPatient: PatientData = {
      ...mockPatient,
      resultatsAnalyses: [],
      observationsCliniques: [],
      recommandations: [],
    };
    render(<PatientRecord patient={emptyPatient} />);
    expect(screen.getByText(/aucun résultat d.analyse/i)).toBeInTheDocument();
  });

  it('les onglets ont une taille minimale de 48px', () => {
    render(<PatientRecord patient={mockPatient} />);
    const tabs = screen.getAllByRole('tab');
    tabs.forEach((tab) => {
      expect(tab.style.minHeight).toBe('48px');
      expect(tab.style.minWidth).toBe('48px');
    });
  });
});
