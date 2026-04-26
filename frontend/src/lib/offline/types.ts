/**
 * Types for offline mode, cached data, sync queue, and conflict resolution.
 */

// --- Cached Patient Data ---

export interface CachedPatient {
  id: string;
  data: unknown; // Full patient record as returned by GraphQL
  cachedAt: number; // Unix timestamp ms
  expiresAt: number; // cachedAt + 24h
}

// --- Sync Queue (File_Synchronisation) ---

export type OfflineOperationType = 'ajouterObservation' | 'ajouterResultatAnalyse';

export interface OfflineOperation {
  id: string; // UUID
  type: OfflineOperationType;
  payload: Record<string, unknown>;
  createdAt: number; // Unix timestamp ms — used for chronological ordering
  patientId: string;
}

// --- Sync Conflicts ---

export interface SyncConflict {
  patientId: string;
  versionLocale: unknown;
  versionServeur: unknown;
  horodatage: string; // ISO datetime
}

export interface SyncResult {
  success: boolean;
  conflicts: SyncConflict[];
}

// --- Encryption ---

export interface EncryptedPayload {
  iv: string; // base64
  ciphertext: string; // base64
}

// --- Offline Context ---

export interface OfflineState {
  isOnline: boolean;
  isOfflineMode: boolean;
  pendingOperationsCount: number;
  isSyncing: boolean;
  lastSyncAt: number | null;
  conflicts: SyncConflict[];
}
