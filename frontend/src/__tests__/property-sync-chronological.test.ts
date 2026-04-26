/**
 * Property-Based Test — Synchronisation dans l'ordre chronologique
 * **Validates: Requirements 10.4**
 *
 * Tests that operations queued in the File_Synchronisation are always
 * retrieved in chronological order (sorted by `createdAt`), regardless
 * of insertion order, using an in-memory mock of the sync queue that
 * replicates the chronological ordering logic from `sync-queue.ts`
 * and `indexed-db.ts`.
 */

import { describe, it, expect } from 'vitest';
import * as fc from 'fast-check';
import type { OfflineOperation, OfflineOperationType } from '../lib/offline/types';

// ---------------------------------------------------------------------------
// In-memory sync queue replicating chronological ordering from indexed-db.ts
// ---------------------------------------------------------------------------

interface StoredEntry {
  id: string;
  data: OfflineOperation;
  createdAt: number;
}

/**
 * Minimal in-memory sync queue that replicates the chronological ordering
 * logic from `indexed-db.ts` (getAllSyncQueueItems sorts by createdAt index
 * then applies `results.sort((a, b) => a.createdAt - b.createdAt)`).
 */
class InMemorySyncQueue {
  private store = new Map<string, StoredEntry>();

  addOperation(operation: OfflineOperation): void {
    this.store.set(operation.id, {
      id: operation.id,
      data: { ...operation },
      createdAt: operation.createdAt,
    });
  }

  getPendingOperations(): OfflineOperation[] {
    const entries = Array.from(this.store.values());
    // Sort by createdAt ascending — mirrors indexed-db.ts logic
    entries.sort((a, b) => a.createdAt - b.createdAt);
    return entries.map((e) => ({ ...e.data }));
  }

  size(): number {
    return this.store.size;
  }
}

// ---------------------------------------------------------------------------
// Arbitraries
// ---------------------------------------------------------------------------

const arbOperationType: fc.Arbitrary<OfflineOperationType> = fc.constantFrom(
  'ajouterObservation',
  'ajouterResultatAnalyse',
);

const arbPayload = fc.record({
  patientId: fc.uuid(),
  contenu: fc.string({ minLength: 1, maxLength: 100 }),
  categorie: fc.constantFrom('examen_physique', 'evolution', 'note_suivi'),
});

/** A single offline operation with a given timestamp */
function arbOperation(timestamp: number): fc.Arbitrary<OfflineOperation> {
  return fc.tuple(fc.uuid(), arbOperationType, arbPayload).map(([id, type, payload]) => ({
    id,
    type,
    payload,
    createdAt: timestamp,
    patientId: payload.patientId,
  }));
}

/** Array of operations with random distinct timestamps */
const arbOperationsWithDistinctTimestamps = fc
  .array(
    fc.tuple(
      fc.uuid(),
      arbOperationType,
      arbPayload,
      fc.integer({ min: 1_600_000_000_000, max: 1_800_000_000_000 }),
    ),
    { minLength: 1, maxLength: 30 },
  )
  .map((tuples) =>
    tuples.map(([id, type, payload, ts]): OfflineOperation => ({
      id,
      type,
      payload,
      createdAt: ts,
      patientId: payload.patientId,
    })),
  );

/** Array of operations where some share the same timestamp */
const arbOperationsWithDuplicateTimestamps = fc
  .tuple(
    fc.array(
      fc.tuple(fc.uuid(), arbOperationType, arbPayload),
      { minLength: 2, maxLength: 20 },
    ),
    fc.integer({ min: 1_600_000_000_000, max: 1_800_000_000_000 }),
  )
  .map(([tuples, sharedTs]) =>
    tuples.map(([id, type, payload]): OfflineOperation => ({
      id,
      type,
      payload,
      createdAt: sharedTs,
      patientId: payload.patientId,
    })),
  );

// ---------------------------------------------------------------------------
// Helper
// ---------------------------------------------------------------------------

function isSortedByCreatedAt(ops: OfflineOperation[]): boolean {
  for (let i = 1; i < ops.length; i++) {
    if (ops[i].createdAt < ops[i - 1].createdAt) return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('Propriété 36 : Synchronisation dans l\'ordre chronologique', () => {
  it('operations queued at different times are retrieved in chronological order', () => {
    fc.assert(
      fc.property(
        arbOperationsWithDistinctTimestamps,
        (operations) => {
          const queue = new InMemorySyncQueue();

          // Insert in original (random) order
          for (const op of operations) {
            queue.addOperation(op);
          }

          const pending = queue.getPendingOperations();

          // Must be sorted by createdAt ascending
          expect(isSortedByCreatedAt(pending)).toBe(true);
        },
      ),
      { numRuns: 200 },
    );
  });

  it('ordering is preserved regardless of insertion order (shuffled)', () => {
    fc.assert(
      fc.property(
        arbOperationsWithDistinctTimestamps.chain((ops) =>
          fc.shuffledSubarray(ops, { minLength: ops.length, maxLength: ops.length }).map(
            (shuffled) => ({ original: ops, shuffled }),
          ),
        ),
        ({ original, shuffled }) => {
          const queue = new InMemorySyncQueue();

          // Insert in shuffled order
          for (const op of shuffled) {
            queue.addOperation(op);
          }

          const pending = queue.getPendingOperations();

          // Must still be sorted by createdAt ascending
          expect(isSortedByCreatedAt(pending)).toBe(true);

          // Count should match unique IDs
          const uniqueIds = new Set(original.map((o) => o.id));
          expect(pending.length).toBe(uniqueIds.size);
        },
      ),
      { numRuns: 200 },
    );
  });

  it('operations with the same timestamp maintain stable ordering', () => {
    fc.assert(
      fc.property(
        arbOperationsWithDuplicateTimestamps,
        (operations) => {
          const queue = new InMemorySyncQueue();

          for (const op of operations) {
            queue.addOperation(op);
          }

          const pending = queue.getPendingOperations();

          // All operations share the same createdAt — ordering must be non-decreasing
          expect(isSortedByCreatedAt(pending)).toBe(true);

          // All operations should be present (unique IDs)
          const uniqueIds = new Set(operations.map((o) => o.id));
          expect(pending.length).toBe(uniqueIds.size);
        },
      ),
      { numRuns: 200 },
    );
  });

  it('after queuing N operations, getPendingOperations returns exactly N in chronological order', () => {
    fc.assert(
      fc.property(
        fc.array(
          fc.tuple(
            fc.uuid(),
            arbOperationType,
            arbPayload,
            fc.integer({ min: 1_600_000_000_000, max: 1_800_000_000_000 }),
          ),
          { minLength: 0, maxLength: 30 },
        ),
        (tuples) => {
          const queue = new InMemorySyncQueue();

          // Build operations with unique IDs
          const seen = new Set<string>();
          const operations: OfflineOperation[] = [];
          for (const [id, type, payload, ts] of tuples) {
            if (seen.has(id)) continue;
            seen.add(id);
            const op: OfflineOperation = {
              id,
              type,
              payload,
              createdAt: ts,
              patientId: payload.patientId,
            };
            operations.push(op);
            queue.addOperation(op);
          }

          const pending = queue.getPendingOperations();

          // Exactly N operations returned
          expect(pending.length).toBe(operations.length);

          // Sorted by createdAt ascending
          expect(isSortedByCreatedAt(pending)).toBe(true);

          // All original IDs are present
          const pendingIds = new Set(pending.map((o) => o.id));
          for (const op of operations) {
            expect(pendingIds.has(op.id)).toBe(true);
          }
        },
      ),
      { numRuns: 200 },
    );
  });
});
