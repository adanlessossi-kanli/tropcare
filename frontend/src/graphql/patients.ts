import { gql } from '@apollo/client';

// --- Fragments ---

export const PATIENT_FIELDS = gql`
  fragment PatientFields on Patient {
    id
    nom
    prenom
    dateNaissance
    sexe
    telephone
    adresse
    motifConsultation
    dateAdmission
    statutPriseEnCharge
    version
    creeLe
    modifieLe
  }
`;

export const RESULTAT_ANALYSE_FIELDS = gql`
  fragment ResultatAnalyseFields on ResultatAnalyse {
    id
    typeAnalyse
    description
    resultats
    statut
    dateRealisation
    enregistrePar {
      id
      nom
      prenom
    }
    creeLe
  }
`;

export const OBSERVATION_CLINIQUE_FIELDS = gql`
  fragment ObservationCliniqueFields on ObservationClinique {
    id
    categorie
    contenu
    utilisateur {
      id
      nom
      prenom
    }
    horodatage
  }
`;

// --- Queries ---

export const GET_PATIENT = gql`
  ${PATIENT_FIELDS}
  ${RESULTAT_ANALYSE_FIELDS}
  ${OBSERVATION_CLINIQUE_FIELDS}
  query GetPatient($id: ID!) {
    patient(id: $id) {
      ...PatientFields
      resultatsAnalyses {
        ...ResultatAnalyseFields
      }
      observationsCliniques {
        ...ObservationCliniqueFields
      }
      recommandations {
        id
        statut
        creeLe
        resultatTriage {
          niveauGravite
          justification
        }
        diagnosticsDifferentiels {
          nom
          scoreConfiance
        }
      }
    }
  }
`;

export const RECHERCHER_PATIENTS = gql`
  ${PATIENT_FIELDS}
  query RechercherPatients($terme: String!, $first: Int, $after: String) {
    rechercherPatients(terme: $terme, first: $first, after: $after) {
      edges {
        node {
          ...PatientFields
        }
        cursor
      }
      pageInfo {
        hasNextPage
        endCursor
      }
      totalCount
    }
  }
`;

export const DOUBLONS_POTENTIELS = gql`
  ${PATIENT_FIELDS}
  query DoublonsPotentiels($input: CreerPatientInput!) {
    doublonsPotentiels(input: $input) {
      ...PatientFields
    }
  }
`;

// --- Mutations ---

export const CREER_PATIENT = gql`
  ${PATIENT_FIELDS}
  mutation CreerPatient($input: CreerPatientInput!) {
    creerPatient(input: $input) {
      ...PatientFields
    }
  }
`;

export const MODIFIER_PATIENT = gql`
  ${PATIENT_FIELDS}
  mutation ModifierPatient($id: ID!, $input: ModifierPatientInput!) {
    modifierPatient(id: $id, input: $input) {
      ...PatientFields
    }
  }
`;

export const ENREGISTRER_SORTIE = gql`
  ${PATIENT_FIELDS}
  mutation EnregistrerSortie($input: EnregistrerSortieInput!) {
    enregistrerSortie(input: $input) {
      ...PatientFields
    }
  }
`;

export const ENREGISTRER_TRANSFERT = gql`
  ${PATIENT_FIELDS}
  mutation EnregistrerTransfert($input: EnregistrerSortieInput!) {
    enregistrerTransfert(input: $input) {
      ...PatientFields
    }
  }
`;

export const ENREGISTRER_DECES = gql`
  ${PATIENT_FIELDS}
  mutation EnregistrerDeces($input: EnregistrerDecesInput!) {
    enregistrerDeces(input: $input) {
      ...PatientFields
    }
  }
`;

export const AJOUTER_RESULTAT_ANALYSE = gql`
  ${RESULTAT_ANALYSE_FIELDS}
  mutation AjouterResultatAnalyse($input: AjouterResultatAnalyseInput!) {
    ajouterResultatAnalyse(input: $input) {
      ...ResultatAnalyseFields
    }
  }
`;

export const AJOUTER_OBSERVATION = gql`
  ${OBSERVATION_CLINIQUE_FIELDS}
  mutation AjouterObservation($input: AjouterObservationInput!) {
    ajouterObservation(input: $input) {
      ...ObservationCliniqueFields
    }
  }
`;
