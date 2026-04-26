import { gql } from '@apollo/client';

// --- Fragments ---

export const SOURCE_DOCUMENTAIRE_FIELDS = gql`
  fragment SourceDocumentaireFields on SourceDocumentaire {
    documentId
    nomDocument
    categorie
    datePublication
    scoreSimilarite
    extrait
  }
`;

export const RECOMMANDATION_FIELDS = gql`
  ${SOURCE_DOCUMENTAIRE_FIELDS}
  fragment RecommandationFields on RecommandationClinique {
    id
    resultatTriage {
      niveauGravite
      justification
      sourcesDocumentaires {
        ...SourceDocumentaireFields
      }
    }
    diagnosticsDifferentiels {
      nom
      scoreConfiance
      justification
      sourcesDocumentaires {
        ...SourceDocumentaireFields
      }
    }
    planTraitement {
      diagnostic
      medicaments {
        nom
        disponibleCAME
        alternative
      }
      posologie
      duree
      alertesResistance {
        antibiotique
        pathogene
        tauxResistance
        seuilResistance
        alternativeSuggeree
      }
      sourcesDocumentaires {
        ...SourceDocumentaireFields
      }
    }
    sourcesDocumentaires {
      ...SourceDocumentaireFields
    }
    dateRAM
    statut
    valideePar {
      id
      nom
      prenom
    }
    dateValidation
    motifRejet
    creeLe
  }
`;

// --- Mutations ---

export const SOUMETTRE_CONSULTATION = gql`
  mutation SoumettreConsultation($input: SoumettreConsultationInput!) {
    soumettreConsultation(input: $input) {
      consultationId
      message
    }
  }
`;

export const VALIDER_RECOMMANDATION = gql`
  ${RECOMMANDATION_FIELDS}
  mutation ValiderRecommandation($id: ID!) {
    validerRecommandation(id: $id) {
      ...RecommandationFields
    }
  }
`;

export const REJETER_RECOMMANDATION = gql`
  ${RECOMMANDATION_FIELDS}
  mutation RejeterRecommandation($id: ID!, $motif: String!) {
    rejeterRecommandation(id: $id, motif: $motif) {
      ...RecommandationFields
    }
  }
`;

// --- Queries ---

export const GET_RECOMMANDATION_PAR_CONSULTATION = gql`
  ${RECOMMANDATION_FIELDS}
  query RecommandationParConsultation($consultationId: ID!) {
    recommandationParConsultation(consultationId: $consultationId) {
      ...RecommandationFields
    }
  }
`;

export const GET_RECOMMANDATION = gql`
  ${RECOMMANDATION_FIELDS}
  query Recommandation($id: ID!) {
    recommandation(id: $id) {
      ...RecommandationFields
    }
  }
`;

export const GET_RECOMMANDATIONS_PATIENT = gql`
  ${RECOMMANDATION_FIELDS}
  query RecommandationsPatient($patientId: ID!) {
    recommandationsPatient(patientId: $patientId) {
      ...RecommandationFields
    }
  }
`;

// --- Subscription ---

export const PROGRESSION_PIPELINE = gql`
  subscription ProgressionPipeline($consultationId: ID!) {
    progressionPipeline(consultationId: $consultationId) {
      consultationId
      etape
      message
      timestamp
    }
  }
`;
