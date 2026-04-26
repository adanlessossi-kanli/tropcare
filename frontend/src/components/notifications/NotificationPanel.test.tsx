import React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import { MockedProvider, MockedResponse } from '@apollo/client/testing';
import { describe, it, expect } from 'vitest';
import NotificationPanel from './NotificationPanel';
import { NOTIFICATIONS } from '@/graphql/epidemiology';

function makeNotif(overrides: Record<string, unknown> = {}) {
  return {
    __typename: 'Notification',
    id: 'n1',
    type: 'ALERTE_EPIDEMIO',
    titre: 'Alerte paludisme',
    message: 'Seuil atteint pour le paludisme cette semaine.',
    lue: false,
    acquittee: false,
    entiteType: null,
    entiteId: null,
    creeLe: '2024-06-01T10:00:00Z',
    acquitteeLe: null,
    ...overrides,
  };
}

function makeQueryMock(notifications: ReturnType<typeof makeNotif>[]): MockedResponse {
  return {
    request: {
      query: NOTIFICATIONS,
      variables: { first: 50 },
    },
    result: {
      data: { notifications },
    },
  };
}

function renderWithApollo(mocks: MockedResponse[] = []) {
  return render(
    <MockedProvider mocks={mocks}>
      <NotificationPanel />
    </MockedProvider>,
  );
}

describe('NotificationPanel', () => {
  it('affiche le titre', () => {
    renderWithApollo([makeQueryMock([])]);
    expect(screen.getByText('Notifications')).toBeInTheDocument();
  });

  it('affiche un message de chargement', () => {
    renderWithApollo([makeQueryMock([])]);
    expect(screen.getByText('Chargement des notifications…')).toBeInTheDocument();
  });

  it('affiche un message quand aucune notification', async () => {
    renderWithApollo([makeQueryMock([])]);
    await waitFor(() => {
      expect(screen.getByText('Aucune notification.')).toBeInTheDocument();
    });
  });

  it('affiche les notifications avec titre et message', async () => {
    const notifs = [
      makeNotif({ id: 'n1', titre: 'Alerte paludisme', message: 'Seuil atteint.' }),
      makeNotif({ id: 'n2', titre: 'Alerte choléra', message: 'Cas en hausse.', acquittee: true, acquitteeLe: '2024-06-02T08:00:00Z' }),
    ];
    renderWithApollo([makeQueryMock(notifs)]);

    await waitFor(() => {
      expect(screen.getByText('Alerte paludisme')).toBeInTheDocument();
    });
    expect(screen.getByText('Seuil atteint.')).toBeInTheDocument();
    expect(screen.getByText('Alerte choléra')).toBeInTheDocument();
    expect(screen.getByText('Cas en hausse.')).toBeInTheDocument();
  });

  it('affiche le badge de notifications non acquittées', async () => {
    const notifs = [
      makeNotif({ id: 'n1', acquittee: false }),
      makeNotif({ id: 'n2', acquittee: false }),
    ];
    renderWithApollo([makeQueryMock(notifs)]);

    await waitFor(() => {
      expect(screen.getByText('2 notifications non acquittées')).toBeInTheDocument();
    });
  });

  it('affiche le bouton Acquitter pour les notifications non acquittées', async () => {
    renderWithApollo([makeQueryMock([makeNotif()])]);

    await waitFor(() => {
      expect(screen.getByLabelText('Acquitter la notification : Alerte paludisme')).toBeInTheDocument();
    });
  });

  it('affiche le label Acquittée pour les notifications acquittées', async () => {
    const notif = makeNotif({ acquittee: true, acquitteeLe: '2024-06-02T08:00:00Z' });
    renderWithApollo([makeQueryMock([notif])]);

    await waitFor(() => {
      expect(screen.getByText(/Acquittée/)).toBeInTheDocument();
    });
  });

  it('affiche le bouton Tout acquitter quand il y a des non acquittées', async () => {
    renderWithApollo([makeQueryMock([makeNotif()])]);

    await waitFor(() => {
      expect(screen.getByText('Tout acquitter')).toBeInTheDocument();
    });
  });

  it('n\'affiche pas le bouton Tout acquitter quand toutes sont acquittées', async () => {
    const notif = makeNotif({ acquittee: true });
    renderWithApollo([makeQueryMock([notif])]);

    await waitFor(() => {
      expect(screen.getByText('Alerte paludisme')).toBeInTheDocument();
    });
    expect(screen.queryByText('Tout acquitter')).not.toBeInTheDocument();
  });

  it('le bouton Acquitter a une taille minimale de 48px', async () => {
    renderWithApollo([makeQueryMock([makeNotif()])]);

    await waitFor(() => {
      const btn = screen.getByLabelText('Acquitter la notification : Alerte paludisme');
      expect(btn.style.minHeight).toBe('48px');
      expect(btn.style.minWidth).toBe('48px');
    });
  });

  it('le bouton Tout acquitter a une taille minimale de 48px', async () => {
    renderWithApollo([makeQueryMock([makeNotif()])]);

    await waitFor(() => {
      const btn = screen.getByText('Tout acquitter');
      expect(btn.style.minHeight).toBe('48px');
      expect(btn.style.minWidth).toBe('48px');
    });
  });
});
