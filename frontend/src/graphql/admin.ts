import { gql } from '@apollo/client';

// --- Fragments ---

export const UTILISATEUR_FIELDS = gql`
  fragment UtilisateurFields on Utilisateur {
    id
    nom
    prenom
    email
    role
    actif
  }
`;

export const SEUIL_CONFIGURATION_FIELDS = gql`
  fragment SeuilConfigurationFields on SeuilConfiguration {
    cle
    valeur
    valeurMin
    valeurMax
  }
`;

export const DOCUMENT_CONNAISSANCES_FIELDS = gql`
  fragment DocumentConnaissancesFields on DocumentConnaissances {
    id
    nomFichier
    format
    tailleOctets
    categorie
    datePublication
    chargePar {
      id
      nom
      prenom
    }
    creeLe
  }
`;

export const DONNEES_RAM_FIELDS = gql`
  fragment DonneesRAMFields on DonneesRAM {
    id
    pathogene
    antibiotique
    tauxResistance
    dateMiseAJour
  }
`;

export const JOURNAL_AUDIT_FIELDS = gql`
  fragment JournalAuditFields on JournalAudit {
    id
    utilisateur {
      id
      nom
      prenom
    }
    typeAction
    entiteType
    entiteId
    details
    correlationId
    horodatage
  }
`;

export const CATEGORIE_EPIDEMIO_ADMIN_FIELDS = gql`
  fragment CategorieEpidemioAdminFields on CategorieEpidemio {
    id
    nom
    active
  }
`;

// --- Queries ---

export const GET_UTILISATEURS = gql`
  ${UTILISATEUR_FIELDS}
  query Utilisateurs {
    utilisateurs {
      ...UtilisateurFields
    }
  }
`;

export const GET_SEUILS_CONFIGURATION = gql`
  ${SEUIL_CONFIGURATION_FIELDS}
  query SeuilsConfiguration {
    seuilsConfiguration {
      ...SeuilConfigurationFields
    }
  }
`;

export const GET_DOCUMENTS_CONNAISSANCES = gql`
  ${DOCUMENT_CONNAISSANCES_FIELDS}
  query DocumentsConnaissances($categorie: String, $first: Int, $after: String) {
    documentsConnaissances(categorie: $categorie, first: $first, after: $after) {
      edges {
        node {
          ...DocumentConnaissancesFields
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

export const GET_DONNEES_RAM = gql`
  ${DONNEES_RAM_FIELDS}
  query DonneesRAM($pathogene: String, $antibiotique: String) {
    donneesRAM(pathogene: $pathogene, antibiotique: $antibiotique) {
      ...DonneesRAMFields
    }
  }
`;

export const GET_JOURNAUX_AUDIT = gql`
  ${JOURNAL_AUDIT_FIELDS}
  query JournauxAudit($filtre: FiltreAuditInput!, $first: Int, $after: String, $last: Int, $before: String) {
    journauxAudit(filtre: $filtre, first: $first, after: $after, last: $last, before: $before) {
      edges {
        node {
          ...JournalAuditFields
        }
        cursor
      }
      pageInfo {
        hasNextPage
        hasPreviousPage
        startCursor
        endCursor
      }
      totalCount
    }
  }
`;

export const GET_CATEGORIES_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_ADMIN_FIELDS}
  query CategoriesEpidemioAdmin {
    categoriesEpidemio {
      ...CategorieEpidemioAdminFields
    }
  }
`;


// --- Mutations ---

export const CREER_UTILISATEUR = gql`
  ${UTILISATEUR_FIELDS}
  mutation CreerUtilisateur($input: CreerUtilisateurInput!) {
    creerUtilisateur(input: $input) {
      ...UtilisateurFields
    }
  }
`;

export const MODIFIER_UTILISATEUR = gql`
  ${UTILISATEUR_FIELDS}
  mutation ModifierUtilisateur($id: ID!, $role: Role, $actif: Boolean) {
    modifierUtilisateur(id: $id, role: $role, actif: $actif) {
      ...UtilisateurFields
    }
  }
`;

export const REINITIALISER_MOT_DE_PASSE = gql`
  mutation ReinitialiserMotDePasse($utilisateurId: ID!) {
    reinitialiserMotDePasse(utilisateurId: $utilisateurId)
  }
`;

export const INVALIDER_SESSION = gql`
  mutation InvaliderSession($sessionId: ID!) {
    invaliderSession(sessionId: $sessionId)
  }
`;

export const SUPPRIMER_DOCUMENT = gql`
  mutation SupprimerDocument($id: ID!) {
    supprimerDocument(id: $id)
  }
`;

export const IMPORTER_DONNEES_RAM = gql`
  mutation ImporterDonneesRAM($donnees: [ImporterRAMInput!]!) {
    importerDonneesRAM(donnees: $donnees)
  }
`;

export const MODIFIER_SEUIL = gql`
  ${SEUIL_CONFIGURATION_FIELDS}
  mutation ModifierSeuil($cle: String!, $valeur: Float!) {
    modifierSeuil(cle: $cle, valeur: $valeur) {
      ...SeuilConfigurationFields
    }
  }
`;

export const AJOUTER_CATEGORIE_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_ADMIN_FIELDS}
  mutation AjouterCategorieEpidemio($nom: String!) {
    ajouterCategorieEpidemio(nom: $nom) {
      ...CategorieEpidemioAdminFields
    }
  }
`;

export const MODIFIER_CATEGORIE_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_ADMIN_FIELDS}
  mutation ModifierCategorieEpidemio($id: ID!, $nom: String!) {
    modifierCategorieEpidemio(id: $id, nom: $nom) {
      ...CategorieEpidemioAdminFields
    }
  }
`;

export const DESACTIVER_CATEGORIE_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_ADMIN_FIELDS}
  mutation DesactiverCategorieEpidemio($id: ID!) {
    desactiverCategorieEpidemio(id: $id) {
      ...CategorieEpidemioAdminFields
    }
  }
`;

export const REACTIVER_CATEGORIE_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_ADMIN_FIELDS}
  mutation ReactiverCategorieEpidemio($id: ID!) {
    reactiverCategorieEpidemio(id: $id) {
      ...CategorieEpidemioAdminFields
    }
  }
`;
