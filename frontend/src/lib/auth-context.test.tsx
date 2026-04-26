import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import React from 'react';
import { AuthProvider, useAuth } from './auth-context';
import * as api from './api';

// Mock the api module
vi.mock('./api', () => ({
  login: vi.fn(),
  logout: vi.fn(),
  refreshToken: vi.fn(),
  ApiError: class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.status = status;
      this.name = 'ApiError';
    }
  },
}));

function makeJwt(payload: Record<string, unknown>): string {
  const header = btoa(JSON.stringify({ alg: 'RS256' }));
  const body = btoa(JSON.stringify(payload));
  return `${header}.${body}.signature`;
}

function TestConsumer() {
  const { utilisateur, isLoading, login, logout } = useAuth();
  return (
    <div>
      <span data-testid="loading">{String(isLoading)}</span>
      <span data-testid="user">{utilisateur ? utilisateur.email : 'null'}</span>
      <button onClick={() => login('test@e.tg', 'pass')}>Login</button>
      <button onClick={() => logout()}>Logout</button>
    </div>
  );
}

beforeEach(() => {
  vi.clearAllMocks();
  // By default, refresh fails (no session)
  vi.mocked(api.refreshToken).mockRejectedValue(new Error('no session'));
});

describe('AuthProvider', () => {
  it('démarre en chargement puis passe à non-authentifié si refresh échoue', async () => {
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    // Initially loading
    expect(screen.getByTestId('loading').textContent).toBe('true');

    await waitFor(() => {
      expect(screen.getByTestId('loading').textContent).toBe('false');
    });
    expect(screen.getByTestId('user').textContent).toBe('null');
  });

  it('restaure la session si refresh réussit', async () => {
    const token = makeJwt({
      sub: 'u1',
      nom: 'Doe',
      prenom: 'John',
      email: 'j@e.tg',
      role: 'medecin',
      exp: Math.floor(Date.now() / 1000) + 900,
    });
    vi.mocked(api.refreshToken).mockResolvedValueOnce({ accessToken: token });

    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('j@e.tg');
    });
  });

  it('login met à jour l\'utilisateur', async () => {
    const token = makeJwt({
      sub: 'u2',
      nom: 'Ama',
      prenom: 'Kofi',
      email: 'k@e.tg',
      role: 'administrateur',
      exp: Math.floor(Date.now() / 1000) + 900,
    });
    vi.mocked(api.login).mockResolvedValueOnce({
      accessToken: token,
      utilisateur: {
        id: 'u2',
        nom: 'Ama',
        prenom: 'Kofi',
        email: 'k@e.tg',
        role: 'administrateur',
        actif: true,
      },
    });

    const user = userEvent.setup();
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('loading').textContent).toBe('false');
    });

    await act(async () => {
      await user.click(screen.getByText('Login'));
    });

    expect(screen.getByTestId('user').textContent).toBe('k@e.tg');
  });

  it('logout efface l\'utilisateur', async () => {
    const token = makeJwt({
      sub: 'u1',
      nom: 'Doe',
      prenom: 'John',
      email: 'j@e.tg',
      role: 'medecin',
      exp: Math.floor(Date.now() / 1000) + 900,
    });
    vi.mocked(api.refreshToken).mockResolvedValueOnce({ accessToken: token });
    vi.mocked(api.logout).mockResolvedValueOnce(undefined);

    const user = userEvent.setup();
    render(
      <AuthProvider>
        <TestConsumer />
      </AuthProvider>,
    );

    await waitFor(() => {
      expect(screen.getByTestId('user').textContent).toBe('j@e.tg');
    });

    await act(async () => {
      await user.click(screen.getByText('Logout'));
    });

    expect(screen.getByTestId('user').textContent).toBe('null');
  });
});
