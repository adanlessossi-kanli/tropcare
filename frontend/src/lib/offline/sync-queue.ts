/**
 * Sync queue management (File_Synchronisation) for offline operations.
 * Handles creating, queuing, and retrieving offline operations
 * for clinical observations and analysis results.
 */

import type { OfflineOperation, OfflineOperationType } from './types';
import { addToSyncQueue, getAllSyncQueueItems, getSyncQueueCount, removeSyncQueueItem, clearSyncQueue } from './indexed-db';

function generateId(): string {
  return crypto.randomUUID();
}

export async function queueObservation(payload: {
  patientId: string;
  categorie: string;
  contenu: string;
}): Promise<OfflineOperation> {
  const operation: OfflineOperation = {
    id: generateId(),
    type: 'ajouterObservation',
    payload,
    createdAt: Date.now(),
    patientId: payload.patientId,
  };
  await addToSyncQueue(operation);
  return operation;
}

export async function queueResultatAnalyse(payload: {
  patientId: string;
  typeAnalyse: string;
  description: string;
  resultats: Record<string, unknown>;
  dateRealisation: string;
}): Promise<OfflineOperation> {
  const operation: OfflineOperation = {
    id: generateId(),
    type: 'ajouterResultatAnalyse',
    payload,
    createdAt: Date.now(),
    patientId: payload.patientId,
  };
  await addToSyncQueue(operation);
  return operation;
}

export async function getPendingOperations(): Promise<OfflineOperation[]> {
  return getAllSyncQueueItems();
}

export async function getPendingCount(): Promise<number> {
  return getSyncQueueCount();
}

export async function removeOperation(id: string): Promise<void> {
  return removeSyncQueueItem(id);
}

export async function clearAllPending(): Promise<void> {
  return clearSyncQueue();
}

export type { OfflineOperation, OfflineOperationType };
