/**
 * IndexedDB wrapper for encrypted storage with 24h retention.
 * Stores: patient-cache (24h TTL), sync-queue (pending operations), crypto-keys.
 */

import { encrypt, decrypt, generateEncryptionKey, exportKey, importKey } from './crypto';
import type { CachedPatient, OfflineOperation, EncryptedPayload } from './types';

const DB_NAME = 'tropcare-offline';
const DB_VERSION = 1;

const STORES = {
  PATIENT_CACHE: 'patient-cache',
  SYNC_QUEUE: 'sync-queue',
  CRYPTO_KEYS: 'crypto-keys',
} as const;

const TWENTY_FOUR_HOURS_MS = 24 * 60 * 60 * 1000;
const CRYPTO_KEY_ID = 'main-encryption-key';

let dbInstance: IDBDatabase | null = null;
let cryptoKeyCache: CryptoKey | null = null;

function openDB(): Promise<IDBDatabase> {
  if (dbInstance) return Promise.resolve(dbInstance);

  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);

    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORES.PATIENT_CACHE)) {
        db.createObjectStore(STORES.PATIENT_CACHE, { keyPath: 'id' });
      }
      if (!db.objectStoreNames.contains(STORES.SYNC_QUEUE)) {
        const store = db.createObjectStore(STORES.SYNC_QUEUE, { keyPath: 'id' });
        store.createIndex('createdAt', 'createdAt', { unique: false });
      }
      if (!db.objectStoreNames.contains(STORES.CRYPTO_KEYS)) {
        db.createObjectStore(STORES.CRYPTO_KEYS, { keyPath: 'id' });
      }
    };

    request.onsuccess = () => {
      dbInstance = request.result;
      resolve(dbInstance);
    };

    request.onerror = () => reject(request.error);
  });
}

function txStore(
  db: IDBDatabase,
  storeName: string,
  mode: IDBTransactionMode,
): IDBObjectStore {
  const tx = db.transaction(storeName, mode);
  return tx.objectStore(storeName);
}

function idbRequest<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

// --- Crypto Key Management ---

async function getOrCreateCryptoKey(): Promise<CryptoKey> {
  if (cryptoKeyCache) return cryptoKeyCache;

  const db = await openDB();
  const store = txStore(db, STORES.CRYPTO_KEYS, 'readonly');
  const existing = await idbRequest<{ id: string; key: string } | undefined>(
    store.get(CRYPTO_KEY_ID),
  );

  if (existing) {
    cryptoKeyCache = await importKey(existing.key);
    return cryptoKeyCache;
  }

  const newKey = await generateEncryptionKey();
  const exported = await exportKey(newKey);
  const writeStore = txStore(db, STORES.CRYPTO_KEYS, 'readwrite');
  await idbRequest(writeStore.put({ id: CRYPTO_KEY_ID, key: exported }));
  cryptoKeyCache = newKey;
  return newKey;
}

// --- Patient Cache (24h TTL, encrypted) ---

export async function cachePatient(id: string, data: unknown): Promise<void> {
  const key = await getOrCreateCryptoKey();
  const now = Date.now();
  const encrypted = await encrypt(key, JSON.stringify(data));

  const db = await openDB();
  const store = txStore(db, STORES.PATIENT_CACHE, 'readwrite');
  const entry = {
    id,
    data: encrypted,
    cachedAt: now,
    expiresAt: now + TWENTY_FOUR_HOURS_MS,
  };
  await idbRequest(store.put(entry));
}

export async function getCachedPatient(id: string): Promise<CachedPatient | null> {
  const db = await openDB();
  const store = txStore(db, STORES.PATIENT_CACHE, 'readonly');
  const entry = await idbRequest<
    { id: string; data: EncryptedPayload; cachedAt: number; expiresAt: number } | undefined
  >(store.get(id));

  if (!entry) return null;
  if (Date.now() > entry.expiresAt) {
    // Expired — remove it
    const writeStore = txStore(db, STORES.PATIENT_CACHE, 'readwrite');
    await idbRequest(writeStore.delete(id));
    return null;
  }

  const key = await getOrCreateCryptoKey();
  const decrypted = await decrypt(key, entry.data);
  return {
    id: entry.id,
    data: JSON.parse(decrypted),
    cachedAt: entry.cachedAt,
    expiresAt: entry.expiresAt,
  };
}

export async function getAllCachedPatients(): Promise<CachedPatient[]> {
  const db = await openDB();
  const store = txStore(db, STORES.PATIENT_CACHE, 'readonly');
  const allEntries = await idbRequest<
    { id: string; data: EncryptedPayload; cachedAt: number; expiresAt: number }[]
  >(store.getAll());

  const key = await getOrCreateCryptoKey();
  const now = Date.now();
  const results: CachedPatient[] = [];

  for (const entry of allEntries) {
    if (now > entry.expiresAt) continue;
    const decrypted = await decrypt(key, entry.data);
    results.push({
      id: entry.id,
      data: JSON.parse(decrypted),
      cachedAt: entry.cachedAt,
      expiresAt: entry.expiresAt,
    });
  }

  return results;
}

export async function purgeExpiredCache(): Promise<number> {
  const db = await openDB();
  const store = txStore(db, STORES.PATIENT_CACHE, 'readonly');
  const allEntries = await idbRequest<{ id: string; expiresAt: number }[]>(store.getAll());

  const now = Date.now();
  const expired = allEntries.filter((e) => now > e.expiresAt);

  if (expired.length > 0) {
    const writeStore = txStore(db, STORES.PATIENT_CACHE, 'readwrite');
    for (const entry of expired) {
      writeStore.delete(entry.id);
    }
  }

  return expired.length;
}

// --- Sync Queue (File_Synchronisation, encrypted) ---

export async function addToSyncQueue(operation: OfflineOperation): Promise<void> {
  const key = await getOrCreateCryptoKey();
  const encrypted = await encrypt(key, JSON.stringify(operation));

  const db = await openDB();
  const store = txStore(db, STORES.SYNC_QUEUE, 'readwrite');
  await idbRequest(
    store.put({
      id: operation.id,
      data: encrypted,
      createdAt: operation.createdAt,
    }),
  );
}

export async function getAllSyncQueueItems(): Promise<OfflineOperation[]> {
  const db = await openDB();
  const store = txStore(db, STORES.SYNC_QUEUE, 'readonly');
  const index = store.index('createdAt');
  const allEntries = await idbRequest<
    { id: string; data: EncryptedPayload; createdAt: number }[]
  >(index.getAll());

  const key = await getOrCreateCryptoKey();
  const results: OfflineOperation[] = [];

  for (const entry of allEntries) {
    const decrypted = await decrypt(key, entry.data);
    results.push(JSON.parse(decrypted));
  }

  // Already sorted by createdAt index, but ensure chronological order
  results.sort((a, b) => a.createdAt - b.createdAt);
  return results;
}

export async function getSyncQueueCount(): Promise<number> {
  const db = await openDB();
  const store = txStore(db, STORES.SYNC_QUEUE, 'readonly');
  return idbRequest(store.count());
}

export async function removeSyncQueueItem(id: string): Promise<void> {
  const db = await openDB();
  const store = txStore(db, STORES.SYNC_QUEUE, 'readwrite');
  await idbRequest(store.delete(id));
}

export async function clearSyncQueue(): Promise<void> {
  const db = await openDB();
  const store = txStore(db, STORES.SYNC_QUEUE, 'readwrite');
  await idbRequest(store.clear());
}

// --- Utility ---

export async function clearAllOfflineData(): Promise<void> {
  const db = await openDB();
  const tx = db.transaction(
    [STORES.PATIENT_CACHE, STORES.SYNC_QUEUE],
    'readwrite',
  );
  tx.objectStore(STORES.PATIENT_CACHE).clear();
  tx.objectStore(STORES.SYNC_QUEUE).clear();
}

/** Exposed for testing — resets internal state */
export function _resetForTesting(): void {
  dbInstance = null;
  cryptoKeyCache = null;
}
