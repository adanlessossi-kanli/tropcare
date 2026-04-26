const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface Utilisateur {
  id: string;
  nom: string;
  prenom: string;
  email: string;
  role: 'medecin' | 'infirmier' | 'administrateur';
  actif: boolean;
  changement_mdp_requis?: boolean;
}

export interface LoginResponse {
  accessToken: string;
  utilisateur: Utilisateur;
}

export interface RefreshResponse {
  accessToken: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const body = await response.json().catch(() => ({ message: response.statusText }));
    throw new ApiError(response.status, body.message || response.statusText);
  }
  return response.json();
}

export async function login(email: string, motDePasse: string): Promise<LoginResponse> {
  const response = await fetch(`${API_URL}/api/v1/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',
    body: JSON.stringify({ email, motDePasse }),
  });
  return handleResponse<LoginResponse>(response);
}

export async function logout(accessToken: string): Promise<void> {
  await fetch(`${API_URL}/api/v1/auth/logout`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${accessToken}` },
    credentials: 'include',
  });
}

export async function refreshToken(): Promise<RefreshResponse> {
  const response = await fetch(`${API_URL}/api/v1/auth/refresh`, {
    method: 'POST',
    credentials: 'include',
  });
  return handleResponse<RefreshResponse>(response);
}

export async function changePassword(
  accessToken: string,
  ancienMotDePasse: string,
  nouveauMotDePasse: string,
): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1/auth/change-password`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${accessToken}`,
    },
    credentials: 'include',
    body: JSON.stringify({ ancienMotDePasse, nouveauMotDePasse }),
  });
  await handleResponse<{ success: boolean }>(response);
}
