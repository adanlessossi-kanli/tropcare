/**
 * SyncManager — orchestrates synchronization on reconnection.
 * Sends queued operations to the backend in chronological order,
 * handles conflict detection and resolution.
 */

import type { SyncConflict, SyncResult } from './types';
import { getPendingOperations, removeOperation, clearAllPending } from './sync-queue';

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

export interface SyncManagerOptions {
  getAccessToken: () => Promise<string | null>;
  onConflicts?: (conflicts: SyncConflict[]) => void;
  onProgress?: (synced: number, total: number) => void;
  onComplete?: () => void;
  onError?: (error: Error) => void;
}

/**
 * Synchronize all pending offline operations with the backend.
 * Operations are sent in chronological order.
 * Returns conflicts detected during sync.
 */
export async function synchronize(options: SyncManagerOptions): Promise<SyncResult> {
  const { getAccessToken, onConflicts, onProgress, onComplete, onError } = options;

  try {
    const operations = await getPendingOperations();

    if (operations.length === 0) {
      onComplete?.();
      return { success: true, conflicts: [] };
    }

    const token = await getAccessToken();
    if (!token) {
      throw new Error('Impossible de synchroniser : non authentifié');
    }

    // Send operations as JSON array to the synchroniserOperations mutation
    const operationsPayload = operations.map((op) => ({
      id: op.id,
      type: op.type,
      payload: op.payload,
      createdAt: new Date(op.createdAt).toISOString(),
      patientId: op.patientId,
    }));

    const response = await fetch(`${API_URL}/graphql`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      credentials: 'include',
      body: JSON.stringify({
        query: SYNC_MUTATION,
        variables: { operations: operationsPayload },
      }),
    });

    if (!response.ok) {
      throw new Error(`Erreur de synchronisation : ${response.status}`);
    }

    const result = await response.json();

    if (result.errors) {
      throw new Error(result.errors[0]?.message || 'Erreur GraphQL lors de la synchronisation');
    }

    const conflicts: SyncConflict[] =
      result.data?.synchroniserOperations?.map(
        (c: { patientId: string; versionLocale: unknown; versionServeur: unknown; horodatage: string }) => ({
          patientId: c.patientId,
          versionLocale: c.versionLocale,
          versionServeur: c.versionServeur,
          horodatage: c.horodatage,
        }),
      ) ?? [];

    // Clear synced operations
    await clearAllPending();
    onProgress?.(operations.length, operations.length);

    if (conflicts.length > 0) {
      onConflicts?.(conflicts);
    }

    onComplete?.();
    return { success: true, conflicts };
  } catch (error) {
    const err = error instanceof Error ? error : new Error(String(error));
    onError?.(err);
    return { success: false, conflicts: [] };
  }
}

const SYNC_MUTATION = `
  mutation SynchroniserOperations($operations: [JSON!]!) {
    synchroniserOperations(operations: $operations) {
      patientId
      versionLocale
      versionServeur
      horodatage
    }
  }
`;

/**
 * Ping the backend to check connectivity.
 * Returns true if the server is reachable.
 */
export async function pingServer(): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4000);
    const response = await fetch(`${API_URL}/api/v1/health`, {
      method: 'GET',
      signal: controller.signal,
    });
    clearTimeout(timeout);
    return response.ok;
  } catch {
    return false;
  }
}
