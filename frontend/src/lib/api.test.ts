import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { login, logout, refreshToken, changePassword, ApiError } from './api';

const mockFetch = vi.fn();
global.fetch = mockFetch;

beforeEach(() => {
  mockFetch.mockReset();
});

describe('api — login', () => {
  it('envoie les identifiants et retourne le token et utilisateur', async () => {
    const payload = {
      accessToken: 'tok123',
      utilisateur: { id: '1', nom: 'Doe', prenom: 'John', email: 'j@e.tg', role: 'medecin', actif: true },
    };
    mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve(payload) });

    const result = await login('j@e.tg', 'secret');

    expect(result).toEqual(payload);
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/auth/login'),
      expect.objectContaining({
        method: 'POST',
        credentials: 'include',
        body: JSON.stringify({ email: 'j@e.tg', motDePasse: 'secret' }),
      }),
    );
  });

  it('lance ApiError sur réponse non-ok', async () => {
    mockFetch.mockResolvedValue({
      ok: false,
      status: 401,
      statusText: 'Unauthorized',
      json: () => Promise.resolve({ message: 'Identifiants invalides' }),
    });

    await expect(login('bad@e.tg', 'wrong')).rejects.toThrow(ApiError);

    try {
      await login('bad@e.tg', 'wrong');
    } catch (e) {
      expect(e).toBeInstanceOf(ApiError);
      expect((e as ApiError).status).toBe(401);
    }
  });
});

describe('api — logout', () => {
  it('envoie le token dans le header Authorization', async () => {
    mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ success: true }) });

    await logout('tok123');

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/auth/logout'),
      expect.objectContaining({
        method: 'POST',
        headers: { Authorization: 'Bearer tok123' },
        credentials: 'include',
      }),
    );
  });
});

describe('api — refreshToken', () => {
  it('retourne un nouveau accessToken', async () => {
    mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ accessToken: 'new-tok' }) });

    const result = await refreshToken();

    expect(result.accessToken).toBe('new-tok');
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/auth/refresh'),
      expect.objectContaining({ method: 'POST', credentials: 'include' }),
    );
  });
});

describe('api — changePassword', () => {
  it('envoie ancien et nouveau mot de passe', async () => {
    mockFetch.mockResolvedValueOnce({ ok: true, json: () => Promise.resolve({ success: true }) });

    await changePassword('tok123', 'ancien', 'nouveau');

    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/auth/change-password'),
      expect.objectContaining({
        method: 'POST',
        headers: expect.objectContaining({ Authorization: 'Bearer tok123' }),
        body: JSON.stringify({ ancienMotDePasse: 'ancien', nouveauMotDePasse: 'nouveau' }),
      }),
    );
  });
});
