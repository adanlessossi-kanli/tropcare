/**
 * Property-Based Test — Aller-retour sérialisation JSON (frontend)
 * **Validates: Requirements 7.12**
 *
 * Tests that for all valid JSON-serializable objects, deserialization then
 * re-serialization produces an equivalent object (round-trip property).
 * This applies to all domain types used in TropCare: patient data,
 * observations, analysis results, recommendations, sync operations,
 * and cached data stored in IndexedDB.
 *
 * Note: Date objects are NOT JSON-safe (they serialize to strings).
 * Only JSON-safe values (strings, numbers, booleans, null, arrays, objects)
 * are tested. Domain objects use ISO string dates.
 */

import { describe, it, expect } from 'vitest';
import * as fc from 'fast-check';

// ---------------------------------------------------------------------------
// Domain-specific arbitraries matching TropCare types
// ---------------------------------------------------------------------------

/** Patient record as returned by GraphQL / stored in cache */
const arbPatientRecord = fc.record({
  id: fc.uuid(),
  nom: fc.string({ minLength: 1, maxLength: 50 }),
  prenom: fc.string({ minLength: 1, maxLength: 50 }),
  dateNaissance: fc.date({ min: new Date('1920-01-01'), max: new Date('2024-12-31') }).map((d) => d.toISOString().slice(0, 10)),
  sexe: fc.constantFrom('M', 'F'),
  telephone: fc.option(fc.stringMatching(/^\+228\d{8}$/), { nil: null }),
  adresse: fc.option(fc.string({ minLength: 0, maxLength: 100 }), { nil: null }),
  motifConsultation: fc.string({ minLength: 1, maxLength: 200 }),
  dateAdmission: fc.date({ min: new Date('2020-01-01'), max: new Date('2025-12-31') }).map((d) => d.toISOString()),
  statutPriseEnCharge: fc.constantFrom(
    'EN_ATTENTE', 'EN_TRAITEMENT', 'SORTI_GUERISON',
    'SORTI_CONTRE_AVIS', 'TRANSFERE', 'DECEDE',
  ),
  version: fc.nat({ max: 1000 }),
});

/** Offline operation (File_Synchronisation) */
const arbOfflineOperation = fc.record({
  id: fc.uuid(),
  type: fc.constantFrom('ajouterObservation', 'ajouterResultatAnalyse'),
  payload: fc.record({
    patientId: fc.uuid(),
    contenu: fc.string({ minLength: 1, maxLength: 200 }),
    categorie: fc.constantFrom('examen_physique', 'evolution', 'note_suivi'),
  }),
  createdAt: fc.integer({ min: 1_600_000_000_000, max: 1_800_000_000_000 }),
  patientId: fc.uuid(),
});

/** Sync conflict */
const arbSyncConflict = fc.record({
  patientId: fc.uuid(),
  versionLocale: fc.record({
    nom: fc.string({ minLength: 1, maxLength: 30 }),
    version: fc.nat({ max: 100 }),
  }),
  versionServeur: fc.record({
    nom: fc.string({ minLength: 1, maxLength: 30 }),
    version: fc.nat({ max: 100 }),
  }),
  horodatage: fc.date({ min: new Date('2020-01-01'), max: new Date('2025-12-31') }).map((d) => d.toISOString()),
});

/** Cached patient entry (as stored in IndexedDB after decryption) */
const arbCachedPatientEntry = fc.record({
  id: fc.uuid(),
  data: arbPatientRecord,
  cachedAt: fc.integer({ min: 1_600_000_000_000, max: 1_800_000_000_000 }),
  expiresAt: fc.integer({ min: 1_600_000_000_000, max: 1_900_000_000_000 }),
});

/** Analysis result */
const arbAnalysisResult = fc.record({
  id: fc.uuid(),
  typeAnalyse: fc.constantFrom('BIOLOGIE', 'IMAGERIE', 'MICROBIOLOGIE'),
  description: fc.string({ minLength: 1, maxLength: 200 }),
  resultats: fc.dictionary(
    fc.string({ minLength: 1, maxLength: 20 }),
    fc.oneof(
      fc.float({ min: 0, max: 10000, noNaN: true, noDefaultInfinity: true }),
      fc.string({ minLength: 1, maxLength: 50 }),
      fc.boolean(),
    ),
  ),
  statut: fc.constantFrom('EN_ATTENTE', 'VALIDE'),
  dateRealisation: fc.date({ min: new Date('2020-01-01'), max: new Date('2025-12-31') }).map((d) => d.toISOString().slice(0, 10)),
});

/** Recommendation with nested structures */
const arbRecommendation = fc.record({
  id: fc.uuid(),
  resultatTriage: fc.record({
    niveauGravite: fc.constantFrom('URGENCE_CRITIQUE', 'URGENCE_MODEREE', 'CONSULTATION_STANDARD'),
    justification: fc.string({ minLength: 1, maxLength: 200 }),
  }),
  diagnosticsDifferentiels: fc.array(
    fc.record({
      nom: fc.string({ minLength: 1, maxLength: 100 }),
      scoreConfiance: fc.float({ min: 0, max: 1, noNaN: true }),
      justification: fc.string({ minLength: 1, maxLength: 200 }),
    }),
    { minLength: 0, maxLength: 5 },
  ),
  planTraitement: fc.array(
    fc.record({
      diagnostic: fc.string({ minLength: 1, maxLength: 100 }),
      medicaments: fc.array(
        fc.record({
          nom: fc.string({ minLength: 1, maxLength: 50 }),
          disponibleCAME: fc.boolean(),
          alternative: fc.option(fc.string({ minLength: 1, maxLength: 50 }), { nil: null }),
        }),
        { minLength: 0, maxLength: 3 },
      ),
      posologie: fc.string({ minLength: 1, maxLength: 100 }),
      duree: fc.string({ minLength: 1, maxLength: 50 }),
    }),
    { minLength: 0, maxLength: 5 },
  ),
  statut: fc.constantFrom('EN_ATTENTE', 'VALIDEE', 'REJETEE'),
});

// ---------------------------------------------------------------------------
// Helper
// ---------------------------------------------------------------------------

function jsonRoundTrip<T>(value: T): T {
  return JSON.parse(JSON.stringify(value));
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('Propriété 18 : Aller-retour sérialisation JSON (frontend)', () => {
  it('arbitrary JSON values survive JSON.parse(JSON.stringify(x)) — idempotent round-trip', () => {
    fc.assert(
      fc.property(fc.jsonValue(), (value) => {
        const first = jsonRoundTrip(value);
        const second = jsonRoundTrip(first);
        // After one round-trip, the value is fully JSON-normalized.
        // A second round-trip must produce an identical result.
        expect(second).toEqual(first);
      }),
      { numRuns: 500 },
    );
  });

  it('patient records survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbPatientRecord, (patient) => {
        const roundTripped = jsonRoundTrip(patient);
        expect(roundTripped).toEqual(patient);
      }),
      { numRuns: 200 },
    );
  });

  it('offline operations survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbOfflineOperation, (operation) => {
        const roundTripped = jsonRoundTrip(operation);
        expect(roundTripped).toEqual(operation);
      }),
      { numRuns: 200 },
    );
  });

  it('sync conflicts survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbSyncConflict, (conflict) => {
        const roundTripped = jsonRoundTrip(conflict);
        expect(roundTripped).toEqual(conflict);
      }),
      { numRuns: 200 },
    );
  });

  it('cached patient entries survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbCachedPatientEntry, (entry) => {
        const roundTripped = jsonRoundTrip(entry);
        expect(roundTripped).toEqual(entry);
      }),
      { numRuns: 200 },
    );
  });

  it('analysis results survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbAnalysisResult, (result) => {
        const roundTripped = jsonRoundTrip(result);
        expect(roundTripped).toEqual(result);
      }),
      { numRuns: 200 },
    );
  });

  it('recommendations with nested structures survive the JSON round-trip', () => {
    fc.assert(
      fc.property(arbRecommendation, (recommendation) => {
        const roundTripped = jsonRoundTrip(recommendation);
        expect(roundTripped).toEqual(recommendation);
      }),
      { numRuns: 200 },
    );
  });

  it('nested structures preserve arrays order and length', () => {
    fc.assert(
      fc.property(
        fc.array(fc.jsonValue(), { minLength: 0, maxLength: 20 }),
        (arr) => {
          // First round-trip to normalize values (e.g. -0 → 0)
          const normalized = jsonRoundTrip(arr);
          const roundTripped = jsonRoundTrip(normalized);
          expect(roundTripped).toHaveLength(normalized.length);
          expect(roundTripped).toEqual(normalized);
        },
      ),
      { numRuns: 200 },
    );
  });

  it('double round-trip produces the same result as single round-trip', () => {
    fc.assert(
      fc.property(fc.jsonValue(), (value) => {
        const once = jsonRoundTrip(value);
        const twice = jsonRoundTrip(once);
        expect(twice).toEqual(once);
      }),
      { numRuns: 300 },
    );
  });
});
