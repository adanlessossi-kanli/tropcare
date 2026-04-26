import { gql } from '@apollo/client';

// --- Fragments ---

export const CATEGORIE_EPIDEMIO_FIELDS = gql`
  fragment CategorieEpidemioFields on CategorieEpidemio {
    id
    nom
    active
  }
`;

export const STATISTIQUE_EPIDEMIO_FIELDS = gql`
  fragment StatistiqueEpidemioFields on StatistiqueEpidemio {
    categorie {
      id
      nom
      active
    }
    nombreCas
    periode
  }
`;

export const ALERTE_EPIDEMIO_FIELDS = gql`
  fragment AlerteEpidemioFields on AlerteEpidemio {
    id
    categorie {
      id
      nom
      active
    }
    nombreCas
    periode
    declencheeLe
  }
`;

export const NOTIFICATION_FIELDS = gql`
  fragment NotificationFields on Notification {
    id
    type
    titre
    message
    lue
    acquittee
    entiteType
    entiteId
    creeLe
    acquitteeLe
  }
`;

// --- Queries ---

export const STATISTIQUES_EPIDEMIO = gql`
  ${STATISTIQUE_EPIDEMIO_FIELDS}
  query StatistiquesEpidemio($dateDebut: Date!, $dateFin: Date!) {
    statistiquesEpidemio(dateDebut: $dateDebut, dateFin: $dateFin) {
      ...StatistiqueEpidemioFields
    }
  }
`;

export const CATEGORIES_EPIDEMIO = gql`
  ${CATEGORIE_EPIDEMIO_FIELDS}
  query CategoriesEpidemio {
    categoriesEpidemio {
      ...CategorieEpidemioFields
    }
  }
`;

export const ALERTES_EPIDEMIO = gql`
  ${ALERTE_EPIDEMIO_FIELDS}
  query AlertesEpidemio($nonLues: Boolean) {
    alertesEpidemio(nonLues: $nonLues) {
      ...AlerteEpidemioFields
    }
  }
`;

export const NOTIFICATIONS_NON_LUES = gql`
  ${NOTIFICATION_FIELDS}
  query NotificationsNonLues {
    notificationsNonLues {
      ...NotificationFields
    }
  }
`;

export const NOTIFICATIONS = gql`
  ${NOTIFICATION_FIELDS}
  query Notifications($first: Int, $after: String) {
    notifications(first: $first, after: $after) {
      ...NotificationFields
    }
  }
`;

// --- Mutations ---

export const ACQUITTER_NOTIFICATION = gql`
  ${NOTIFICATION_FIELDS}
  mutation AcquitterNotification($id: ID!) {
    acquitterNotification(id: $id) {
      ...NotificationFields
    }
  }
`;

export const ACQUITTER_TOUTES_NOTIFICATIONS = gql`
  mutation AcquitterToutesNotifications {
    acquitterToutesNotifications
  }
`;

// --- Subscriptions ---

export const ALERTE_EPIDEMIO_SUBSCRIPTION = gql`
  ${ALERTE_EPIDEMIO_FIELDS}
  subscription AlerteEpidemio {
    alerteEpidemio {
      ...AlerteEpidemioFields
    }
  }
`;

export const NOUVELLE_NOTIFICATION_SUBSCRIPTION = gql`
  ${NOTIFICATION_FIELDS}
  subscription NouvelleNotification {
    nouvelleNotification {
      ...NotificationFields
    }
  }
`;
