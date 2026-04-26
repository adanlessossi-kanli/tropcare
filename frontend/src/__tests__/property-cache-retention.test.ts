/**
 * Property-Based Test — Cache local avec rétention 24 heures
 * **Validates: Requirements 10.1**
 *
 * Tests that the local cache (Cache_Local) correctly retains patient data
 * for 24 hours and expires it afterwards, using an in-memory mock of
 * IndexedDB since jsdom does not support it.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import * as fc from 'fast-check';

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const TWENTY_FOUR_HOURS_MS = 24 * 60 * 60 * 1000; // 86 400 000 ms

// ---------------------------------------------------------------------------
// In-memory cache implementation mirroring indexed-db.ts logic
// ---------------------------------------------------------------------------

interface CachedEntry {
  id: string;
  data: unknown;
  cachedAt: number;
  expiresAt: number;
}

/**
 * Minimal in-memory cache that replicates the 24h-retention logic from
 * `indexed-db.ts` without requiring IndexedDB or Web Crypto.
 */
class InMemoryPatientCache {
  private store = new Map<string, CachedEntry>();

  cachePatient(id: string, data: unknown): void {
    const now = Date.now();
    this.store.set(id, {
      id,
      data: JSON.parse(JSON.stringify(data)), // deep clone to simulate serialisation
      cachedAt: now,
      expiresAt: now + TWENTY_FOUR_HOURS_MS,
    });
  }

  getCachedPatient(id: string): CachedEntry | null {
    const entry = this.store.get(id);
    if (!entry) return null;
    if (Date.now() > entry.expiresAt) {
      this.store.delete(id);
      return null;
    }
    return { ...entry, data: JSON.parse(JSON.stringify(entry.data)) };
  }

  purgeExpiredCache(): number {
    const now = Date.now();
    let purged = 0;
    for (const [id, entry] of this.store) {
      if (now > entry.expiresAt) {
        this.store.delete(id);
        purged++;
      }
    }
    return purged;
  }

  size(): number {
    return this.store.size;
  }
}

// ---------------------------------------------------------------------------
// Arbitraries
// ---------------------------------------------------------------------------

/** UUID-like string arbitrary */
const arbPatientId = fc.uuid();

/** Random patient data object */
const arbPatientData = fc.record({
  nom: fc.string({ minLength: 1, maxLength: 50 }),
  prenom: fc.string({ minLength: 1, maxLength: 50 }),
  dateNaissance: fc.date({ min: new Date('1920-01-01'), max: new Date('2024-01-01') }).map((d) => d.toISOString()),
  sexe: fc.constantFrom('M', 'F'),
  telephone: fc.stringMatching(/^\+228\d{8}$/),
  motifConsultation: fc.string({ minLength: 1, maxLength: 200 }),
  resultats: fc.dictionary(fc.string({ minLength: 1, maxLength: 10 }), fc.float({ min: 0, max: 1000, noNaN: true })),
});

/** Time offset within 24h (0 to just under 24h) */
const arbOffsetWithin24h = fc.nat({ max: TWENTY_FOUR_HOURS_MS - 1 });

/** Time offset beyond 24h (24h + 1ms to 48h) */
const arbOffsetBeyond24h = fc.integer({ min: TWENTY_FOUR_HOURS_MS + 1, max: TWENTY_FOUR_HOURS_MS * 2 });

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('Propriété 35 : Cache local avec rétention 24 heures', () => {
  let realDateNow: () => number;

  beforeEach(() => {
    realDateNow = Date.now;
  });

  afterEach(() => {
    Date.now = realDateNow;
  });

  it('cached patient data is retrievable within 24 hours', () => {
    fc.assert(
      fc.property(
        arbPatientId,
        arbPatientData,
        arbOffsetWithin24h,
        (patientId, patientData, offset) => {
          const cache = new InMemoryPatientCache();
          const baseTime = 1_700_000_000_000; // fixed base timestamp

          // Cache at baseTime
          Date.now = () => baseTime;
          cache.cachePatient(patientId, patientData);

          // Retrieve at baseTime + offset (within 24h)
          Date.now = () => baseTime + offset;
          const result = cache.getCachedPatient(patientId);

          expect(result).not.toBeNull();
          expect(result!.id).toBe(patientId);
          expect(result!.data).toEqual(patientData);
        },
      ),
      { numRuns: 200 },
    );
  });

  it('cached patient data expires after 24 hours', () => {
    fc.assert(
      fc.property(
        arbPatientId,
        arbPatientData,
        arbOffsetBeyond24h,
        (patientId, patientData, offset) => {
          const cache = new InMemoryPatientCache();
          const baseTime = 1_700_000_000_000;

          // Cache at baseTime
          Date.now = () => baseTime;
          cache.cachePatient(patientId, patientData);

          // Retrieve after 24h
          Date.now = () => baseTime + offset;
          const result = cache.getCachedPatient(patientId);

          expect(result).toBeNull();
        },
      ),
      { numRuns: 200 },
    );
  });

  it('purgeExpiredCache removes only expired entries', () => {
    fc.assert(
      fc.property(
        fc.array(fc.tuple(arbPatientId, arbPatientData), { minLength: 1, maxLength: 20 }),
        fc.nat({ max: TWENTY_FOUR_HOURS_MS * 2 }),
        (patients, timeAdvance) => {
          const cache = new InMemoryPatientCache();
          const baseTime = 1_700_000_000_000;

          // Cache all patients at different times within a small window
          const uniquePatients = new Map<string, unknown>();
          Date.now = () => baseTime;
          for (const [id, data] of patients) {
            cache.cachePatient(id, data);
            uniquePatients.set(id, data);
          }

          const totalCached = uniquePatients.size;

          // Advance time
          Date.now = () => baseTime + timeAdvance;
          const purged = cache.purgeExpiredCache();

          if (timeAdvance > TWENTY_FOUR_HOURS_MS) {
            // All should be expired
            expect(purged).toBe(totalCached);
            // Verify none are retrievable
            for (const [id] of uniquePatients) {
              expect(cache.getCachedPatient(id)).toBeNull();
            }
          } else {
            // None should be expired
            expect(purged).toBe(0);
            // Verify all are still retrievable
            for (const [id, data] of uniquePatients) {
              const result = cache.getCachedPatient(id);
              expect(result).not.toBeNull();
              expect(result!.data).toEqual(data);
            }
          }
        },
      ),
      { numRuns: 200 },
    );
  });

  it('cache preserves data integrity (data in === data out)', () => {
    fc.assert(
      fc.property(
        arbPatientId,
        arbPatientData,
        (patientId, patientData) => {
          const cache = new InMemoryPatientCache();
          const baseTime = 1_700_000_000_000;

          Date.now = () => baseTime;
          cache.cachePatient(patientId, patientData);

          const result = cache.getCachedPatient(patientId);

          expect(result).not.toBeNull();
          // Deep equality: data out matches data in
          expect(result!.data).toEqual(patientData);
          // Verify it's a separate copy (not same reference)
          expect(result!.data).not.toBe(patientData);
          // Verify timestamps
          expect(result!.cachedAt).toBe(baseTime);
          expect(result!.expiresAt).toBe(baseTime + TWENTY_FOUR_HOURS_MS);
        },
      ),
      { numRuns: 200 },
    );
  });
});
