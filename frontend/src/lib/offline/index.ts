// Types
export type {
  CachedPatient,
  OfflineOperation,
  OfflineOperationType,
  SyncConflict,
  SyncResult,
  EncryptedPayload,
  OfflineState,
} from './types';

// Crypto
export { encrypt, decrypt, generateEncryptionKey, exportKey, importKey } from './crypto';

// IndexedDB
export {
  cachePatient,
  getCachedPatient,
  getAllCachedPatients,
  purgeExpiredCache,
  clearAllOfflineData,
} from './indexed-db';

// Sync Queue
export {
  queueObservation,
  queueResultatAnalyse,
  getPendingOperations,
  getPendingCount,
  removeOperation,
  clearAllPending,
} from './sync-queue';

// Sync Manager
export { synchronize, pingServer } from './sync-manager';
export type { SyncManagerOptions } from './sync-manager';
