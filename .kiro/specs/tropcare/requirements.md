# Document d'Exigences — TropCare

## Introduction

TropCare est une application hospitalière destinée aux établissements de santé du Togo. Elle permet la gestion des patients souffrant de cas épidémiologiques variés (paludisme, fièvre typhoïde, choléra, méningite, etc.) et intègre un pipeline multi-agents LLM couplé à la Génération Augmentée par Récupération (RAG) pour fournir des recommandations diagnostiques et thérapeutiques fondées sur les preuves. Ces recommandations sont calibrées selon l'épidémiologie locale du Togo, les directives de l'OMS, le formulaire de la Centrale d'Achat des Médicaments Essentiels (CAME) et les données locales de résistance antimicrobienne (RAM). Le frontend est développé en Next.js (avec Apollo Client ou urql pour GraphQL) et le backend en Python avec FastAPI, exposant une API GraphQL (Strawberry, approche code-first) complétée par des endpoints REST pour les opérations spécifiques (chargement de fichiers, health check, documentation Swagger). Les embeddings vectoriels de la base de connaissances sont stockés dans Amazon OpenSearch Service. L'environnement de développement local est entièrement conteneurisé via Docker Compose, avec LocalStack 4.14.0 pour l'émulation des services AWS. Les recommandations générées par le Pipeline_Multi_Agents constituent une aide à la décision clinique et ne se substituent en aucun cas au jugement du professionnel de santé.

## Glossaire

- **TropCare** : L'application hospitalière complète, comprenant le frontend et le backend
- **Frontend** : L'interface utilisateur web développée en Next.js, utilisant Apollo Client ou urql pour les communications GraphQL
- **Backend** : Le serveur applicatif développé en Python avec FastAPI, exposant une API GraphQL (via Strawberry, approche code-first) et des endpoints REST pour les opérations non couvertes par GraphQL
- **Pipeline_Multi_Agents** : L'ensemble orchestré d'agents LLM spécialisés qui collaborent pour produire des recommandations cliniques
- **Agent_Triage** : Agent LLM responsable de la classification initiale de la gravité du cas patient
- **Agent_Diagnostic** : Agent LLM responsable de la génération de diagnostics différentiels
- **Agent_Thérapeutique** : Agent LLM responsable de la recommandation de traitements adaptés
- **Moteur_RAG** : Le composant de Génération Augmentée par Récupération qui interroge la base de connaissances médicales via Amazon OpenSearch Service pour enrichir les réponses des agents
- **Base_Connaissances** : L'ensemble des documents indexés comprenant les directives OMS, le formulaire CAME et les données RAM du Togo
- **Index_OpenSearch** : L'index Amazon OpenSearch Service stockant les embeddings vectoriels des documents de la Base_Connaissances, configuré avec un index k-NN et la similarité cosinus comme métrique de distance
- **Dossier_Patient** : L'enregistrement structuré contenant les informations démographiques, cliniques, les résultats d'analyses (biologie, imagerie, microbiologie), les observations cliniques et l'historique médical d'un patient
- **Utilisateur** : Un professionnel de santé (médecin, infirmier) ou un administrateur utilisant TropCare
- **Formulaire_CAME** : Le catalogue des médicaments essentiels disponibles via la Centrale d'Achat des Médicaments Essentiels du Togo
- **Données_RAM** : Les données locales de résistance antimicrobienne collectées au Togo, existant sous deux formes : (1) documents textuels (PDF, DOCX, Excel) indexés par le Moteur_RAG dans la Base_Connaissances, et (2) données tabulaires structurées (taux de résistance par pathogène et par antibiotique) stockées dans une base de données structurée
- **Directives_OMS** : Les protocoles et recommandations cliniques publiés par l'Organisation Mondiale de la Santé
- **Recommandation_Clinique** : Une suggestion diagnostique ou thérapeutique générée par le Pipeline_Multi_Agents et enrichie par le Moteur_RAG, constituant une aide à la décision et non une prescription médicale
- **Cache_Local** : Le stockage local sur le poste client permettant de conserver temporairement les données critiques en cas de perte de connectivité réseau
- **File_Synchronisation** : La file d'attente persistante stockant les opérations effectuées hors ligne en vue de leur synchronisation différée avec le Backend
- **Seuil_Similarité** : Le score minimal de similarité cosinus (valeur par défaut : 0.75, plage configurable : 0.5 à 0.95) utilisé par le Moteur_RAG pour filtrer les fragments documentaires pertinents retournés par l'Index_OpenSearch
- **Seuil_Résistance** : Le taux de résistance antimicrobienne (valeur par défaut : 30 %, plage configurable : 10 % à 50 %) au-delà duquel l'Agent_Thérapeutique signale un risque et propose une alternative
- **Seuil_Alerte_Épidémiologique** : Le nombre de cas par semaine par catégorie épidémiologique au-delà duquel une alerte est déclenchée (valeur par défaut : 10 cas par semaine par catégorie, plage configurable par un administrateur : [1, 100])
- **Score_Confiance** : Un score numérique sur l'échelle [0.0, 1.0] attribué par l'Agent_Diagnostic à chaque diagnostic différentiel, représentant le degré de certitude du diagnostic
- **Statut_Prise_En_Charge** : L'état du parcours patient dans l'établissement, parmi les valeurs suivantes : en_attente_consultation, en_cours_traitement, sorti_guerison, sorti_contre_avis, transfere, decede. Les transitions valides sont : en_attente_consultation → en_cours_traitement ; en_cours_traitement → sorti_guerison | sorti_contre_avis | transfere | decede. Aucune autre transition n'est autorisée (un patient sorti, transféré ou décédé ne peut revenir à un état antérieur)
- **Jeton_Accès** : Le jeton JWT à courte durée de vie utilisé pour authentifier les requêtes API entre le Frontend et le Backend
- **Jeton_Rafraîchissement** : Le jeton opaque à longue durée de vie utilisé pour obtenir un nouveau Jeton_Accès sans nécessiter une nouvelle saisie des identifiants de connexion
- **Session** : L'ensemble constitué d'un Jeton_Accès et d'un Jeton_Rafraîchissement associés à un Utilisateur, un appareil et une date de création
- **Compte_Administrateur_Initial** : Le premier compte Utilisateur avec le rôle administrateur, créé lors du déploiement initial de TropCare pour permettre la configuration du système et la création des autres comptes
- **LocalStack** : L'outil d'émulation locale des services AWS (version 4.14.0) utilisé pour le développement et les tests sans accès à AWS, émulant notamment Amazon OpenSearch Service et Amazon S3
- **Schéma_GraphQL** : La définition formelle des types, requêtes, mutations et souscriptions exposés par l'API GraphQL de TropCare, généré selon une approche code-first avec Strawberry où les types Python servent de source de vérité
- **Environnement_Local** : L'ensemble des services Docker démarrés via docker-compose.yml sur le poste du développeur, incluant le frontend, le backend, la base de données et LocalStack

## Exigences

### Exigence 1 : Enregistrement et gestion des patients à traiter

**User Story :** En tant que professionnel de santé, je veux enregistrer les patients à traiter et gérer leurs dossiers, y compris les résultats d'analyses, les observations cliniques et les données de traitement, afin de suivre leur parcours de soins complet — de l'admission à la sortie — et de prise en charge thérapeutique dans l'établissement.

#### Critères d'acceptation

1. WHEN un Utilisateur soumet le formulaire d'enregistrement avec les données démographiques complètes, THE Backend SHALL créer un Dossier_Patient associé à une prise en charge thérapeutique et retourner un identifiant unique
2. WHEN un Utilisateur recherche un patient par nom, identifiant ou numéro de téléphone, THE Backend SHALL retourner la liste des Dossier_Patient correspondants en moins de 2 secondes
3. WHEN un Utilisateur modifie un Dossier_Patient, THE Backend SHALL sauvegarder les modifications et conserver un historique des versions précédentes
4. THE Backend SHALL valider que les champs obligatoires (nom, prénom, date de naissance, sexe, motif de consultation) sont renseignés avant de créer un Dossier_Patient
5. IF un Utilisateur tente de créer un Dossier_Patient et qu'un doublon potentiel est détecté — c'est-à-dire qu'un Dossier_Patient existant correspond sur au moins DEUX des critères suivants : (1) même nom ET prénom (comparaison insensible à la casse), (2) même date de naissance, (3) même numéro de téléphone — THEN THE Frontend SHALL afficher un avertissement listant les dossiers correspondants et demander confirmation avant de poursuivre
6. WHEN un Dossier_Patient est créé, THE Backend SHALL enregistrer la date d'admission et le Statut_Prise_En_Charge initial (en attente de consultation)
7. WHEN un Utilisateur ajoute un résultat d'analyse (biologie, imagerie, microbiologie) à un Dossier_Patient, THE Backend SHALL associer le résultat au dossier avec la date de réalisation, le type d'analyse et le statut (en attente, validé)
8. WHEN un Utilisateur enregistre une observation clinique dans un Dossier_Patient, THE Backend SHALL sauvegarder l'observation avec l'identifiant de l'Utilisateur, l'horodatage et la catégorie (examen physique, évolution, note de suivi)
9. THE Frontend SHALL afficher dans le Dossier_Patient une vue consolidée regroupant les résultats d'analyses, les observations cliniques et l'historique des traitements prescrits
10. WHEN un Utilisateur enregistre la sortie d'un patient, THE Backend SHALL mettre à jour le Statut_Prise_En_Charge (sorti guérison, sorti contre avis médical), enregistrer la date de sortie et le motif, et clôturer la prise en charge active
11. WHEN un Utilisateur enregistre le transfert d'un patient vers un autre établissement, THE Backend SHALL mettre à jour le Statut_Prise_En_Charge (transféré), enregistrer l'établissement de destination, la date de transfert et le motif
12. WHEN un Utilisateur enregistre le décès d'un patient, THE Backend SHALL mettre à jour le Statut_Prise_En_Charge (décédé), enregistrer la date et l'heure du décès, et verrouiller le Dossier_Patient en écriture sauf pour les administrateurs
13. WHEN un Utilisateur tente de modifier le Statut_Prise_En_Charge d'un Dossier_Patient, THE Backend SHALL valider que la transition demandée est conforme à la machine à états suivante : en_attente_consultation → en_cours_traitement ; en_cours_traitement → sorti_guerison | sorti_contre_avis | transfere | decede. IF la transition demandée n'est pas valide (par exemple, passage de decede à en_cours_traitement, ou de sorti_guerison à en_cours_traitement), THEN THE Backend SHALL rejeter la modification et retourner une erreur INVALID_STATUS_TRANSITION indiquant la transition invalide tentée

### Exigence 2 : Classification épidémiologique des cas

**User Story :** En tant que professionnel de santé, je veux classifier les cas patients selon les catégories épidémiologiques pertinentes au Togo, afin de faciliter le suivi et le reporting épidémiologique.

#### Critères d'acceptation

1. WHEN un Utilisateur associe un diagnostic à un Dossier_Patient, THE Backend SHALL classifier le cas selon les catégories épidémiologiques actives dans le référentiel configurable
2. THE Backend SHALL maintenir un registre des cas épidémiologiques agrégés par catégorie, par période et par établissement
3. WHEN un Utilisateur consulte le tableau de bord épidémiologique, THE Frontend SHALL afficher les statistiques de cas par catégorie sur la période sélectionnée
4. IF une catégorie épidémiologique atteint le Seuil_Alerte_Épidémiologique (valeur par défaut : 10 cas par semaine par catégorie, configurable par un administrateur via l'interface d'administration dans la plage [1, 100]), THEN THE Backend SHALL générer une notification d'alerte in-app à destination des Utilisateurs autorisés
5. WHEN une notification d'alerte épidémiologique est générée, THE Frontend SHALL afficher la notification dans l'interface lorsque l'Utilisateur est connecté, et la notification SHALL persister jusqu'à ce que l'Utilisateur l'acquitte explicitement
6. THE Backend SHALL fournir une interface d'administration permettant aux administrateurs d'ajouter, de modifier, de désactiver et de réactiver des catégories épidémiologiques dans le référentiel, avec un jeu de catégories par défaut comprenant : paludisme, fièvre typhoïde, choléra, méningite, tuberculose, VIH/SIDA, dengue, fièvre de Lassa

### Exigence 3 : Pipeline multi-agents LLM

**User Story :** En tant que professionnel de santé, je veux bénéficier d'une assistance diagnostique et thérapeutique intelligente, afin d'améliorer la qualité et la rapidité de mes décisions cliniques.

#### Critères d'acceptation

1. WHEN un Utilisateur soumet les symptômes et données cliniques d'un patient, THE Pipeline_Multi_Agents SHALL orchestrer séquentiellement l'Agent_Triage, l'Agent_Diagnostic et l'Agent_Thérapeutique pour produire une Recommandation_Clinique
2. THE Agent_Triage SHALL classifier la gravité du cas en trois niveaux (urgence critique, urgence modérée, consultation standard) à partir des symptômes fournis
3. THE Agent_Diagnostic SHALL générer une liste ordonnée de diagnostics différentiels, chaque diagnostic étant accompagné d'un Score_Confiance sur l'échelle [0.0, 1.0], et seuls les diagnostics ayant un Score_Confiance supérieur ou égal à 0.3 SHALL être retenus dans la liste présentée à l'Utilisateur
4. THE Agent_Thérapeutique SHALL proposer un plan de traitement pour chaque diagnostic retenu, en tenant compte des médicaments disponibles dans le Formulaire_CAME
5. WHEN le Pipeline_Multi_Agents produit une Recommandation_Clinique, THE Backend SHALL inclure les sources documentaires utilisées (Directives_OMS, Formulaire_CAME, Données_RAM) avec chaque recommandation
6. IF le Pipeline_Multi_Agents ne parvient pas à produire une Recommandation_Clinique dans un délai de 30 secondes, THEN THE Backend SHALL retourner un message d'erreur explicite et journaliser l'incident. De plus, chaque agent individuel (Agent_Triage, Agent_Diagnostic, Agent_Thérapeutique) SHALL compléter son traitement dans un délai maximal de 10 secondes ; IF un agent dépasse ce délai, THEN THE Backend SHALL interrompre l'agent concerné et journaliser un avertissement
7. THE Frontend SHALL afficher un avertissement visible et permanent accompagnant chaque Recommandation_Clinique, indiquant : « Cette recommandation constitue une aide à la décision clinique générée par intelligence artificielle. Elle ne remplace pas le jugement du professionnel de santé et ne constitue pas une prescription médicale. »
8. WHEN une Recommandation_Clinique est produite, THE Frontend SHALL présenter à l'Utilisateur les options « Valider » et « Rejeter » pour chaque recommandation avant son association au Dossier_Patient
9. WHEN un Utilisateur valide une Recommandation_Clinique, THE Backend SHALL associer la recommandation au Dossier_Patient avec l'identifiant de l'Utilisateur validateur et l'horodatage de validation
10. WHEN un Utilisateur rejette une Recommandation_Clinique, THE Backend SHALL journaliser le rejet avec l'identifiant de l'Utilisateur, l'horodatage et le motif de rejet saisi par l'Utilisateur, et la recommandation ne SHALL pas être associée au Dossier_Patient

### Exigence 4 : Moteur RAG et base de connaissances

**User Story :** En tant que professionnel de santé, je veux que les recommandations soient fondées sur les données médicales les plus pertinentes pour le Togo, afin de garantir des soins adaptés au contexte local.

#### Critères d'acceptation

1. THE Moteur_RAG SHALL indexer les documents textuels de la Base_Connaissances comprenant les Directives_OMS, le Formulaire_CAME et les documents textuels des Données_RAM (PDF, DOCX, TXT, Excel) en générant des embeddings vectoriels stockés dans l'Index_OpenSearch sur Amazon OpenSearch Service
2. WHEN un agent du Pipeline_Multi_Agents formule une requête, THE Moteur_RAG SHALL exécuter une recherche k-NN sur l'Index_OpenSearch avec la similarité cosinus comme métrique de distance et récupérer les fragments documentaires dont le score de similarité est supérieur au Seuil_Similarité (valeur par défaut : 0.75), configurable par un administrateur via l'interface d'administration dans la plage [0.5, 0.95]
3. THE Moteur_RAG SHALL retourner les fragments récupérés avec leurs métadonnées (source, date de publication, catégorie) et le score de similarité cosinus associé à chaque fragment
4. WHEN de nouveaux documents sont ajoutés à la Base_Connaissances, THE Moteur_RAG SHALL générer les embeddings vectoriels et les indexer dans l'Index_OpenSearch sans interrompre le service en cours
5. THE Backend SHALL fournir une API permettant exclusivement aux administrateurs d'ajouter, de mettre à jour et de supprimer des documents de la Base_Connaissances, les fichiers binaires étant stockés dans Amazon S3
6. WHEN un administrateur charge un document dans la Base_Connaissances, THE Backend SHALL valider le format du document (PDF, DOCX, TXT, Excel), vérifier que la taille du fichier ne dépasse pas 50 Mo, stocker le fichier dans Amazon S3, et journaliser l'identifiant de l'administrateur ayant effectué le chargement
7. IF un administrateur tente de charger un document dont la taille dépasse 50 Mo, THEN THE Backend SHALL rejeter le chargement et retourner un message d'erreur indiquant la taille maximale autorisée

### Exigence 5 : Calibration épidémiologique locale

**User Story :** En tant que professionnel de santé, je veux que les recommandations tiennent compte des données de résistance antimicrobienne locales, afin d'éviter de prescrire des traitements inefficaces.

#### Critères d'acceptation

1. WHEN l'Agent_Thérapeutique propose un antibiotique, THE Agent_Thérapeutique SHALL interroger la base de données structurée des Données_RAM du Togo pour obtenir le taux de résistance associé au pathogène et à l'antibiotique concernés
2. IF un antibiotique proposé présente un taux de résistance supérieur au Seuil_Résistance (valeur par défaut : 30 %, configurable par un administrateur via l'interface d'administration dans la plage [10 %, 50 %]), THEN THE Agent_Thérapeutique SHALL signaler le risque de résistance et proposer une alternative
3. THE Backend SHALL permettre la mise à jour périodique des Données_RAM (documents textuels dans la Base_Connaissances et données tabulaires dans la base de données structurée) sans interruption de service
4. WHEN une Recommandation_Clinique est générée, THE Backend SHALL inclure la date de dernière mise à jour des Données_RAM utilisées
5. THE Backend SHALL fournir une API permettant exclusivement aux administrateurs d'importer et de mettre à jour les données tabulaires structurées des Données_RAM (taux de résistance par pathogène et par antibiotique)

### Exigence 6 : Interface utilisateur frontend

**User Story :** En tant que professionnel de santé, je veux une interface intuitive et réactive, afin de pouvoir utiliser l'application efficacement dans un contexte hospitalier à forte charge.

#### Critères d'acceptation

1. THE Frontend SHALL afficher le formulaire de consultation patient avec les champs de saisie des symptômes, signes vitaux et antécédents
2. WHEN le Pipeline_Multi_Agents produit une Recommandation_Clinique, THE Frontend SHALL afficher les résultats de triage, les diagnostics différentiels et le plan de traitement dans des sections distinctes
3. THE Frontend SHALL afficher les sources documentaires associées à chaque Recommandation_Clinique sous forme de références cliquables
4. WHEN le Pipeline_Multi_Agents passe d'une étape de traitement à la suivante (triage, diagnostic, traitement), THE Frontend SHALL mettre à jour l'indicateur de progression pour refléter l'étape en cours
5. THE Frontend SHALL être utilisable sur des écrans de bureau (résolution minimale 1024x768) et sur tablettes (résolution minimale 768x1024)
6. THE Frontend SHALL supporter la navigation en français comme langue unique de l'interface
7. THE Frontend SHALL dimensionner tous les éléments interactifs (boutons, liens, champs de formulaire) avec une zone de toucher minimale de 48x48 pixels CSS indépendants de la densité (conformément aux recommandations Material Design) et ne descendant pas en dessous de 44x44 pixels CSS (conformément au critère de succès WCAG 2.1 2.5.5), afin de garantir une utilisation fiable par des professionnels de santé portant des gants
8. THE Frontend SHALL adapter la mise en page aux orientations portrait et paysage sur tablettes, et WHEN un Utilisateur change l'orientation de l'appareil, THE Frontend SHALL réorganiser la disposition sans perte de contenu, sans perte de fonctionnalité et sans nécessiter de défilement horizontal
9. THE Frontend SHALL supporter les gestes tactiles standards suivants sur tablettes : balayage horizontal (swipe) pour la navigation entre les fiches patient ou les sections du Dossier_Patient, pincement pour zoomer (pinch-to-zoom) sur les images médicales et les documents, et glissement vers le bas (pull-to-refresh) pour actualiser les données affichées. Le geste de balayage horizontal SHALL être implémenté exclusivement dans des zones de contenu dédiées (et non aux bords de l'écran) afin d'éviter les conflits avec les gestes de navigation du navigateur (retour/avance)
10. WHEN un champ de formulaire requiert une saisie numérique (numéro de téléphone, dosage, constantes vitales), THE Frontend SHALL afficher le clavier numérique du système d'exploitation, et WHEN un champ de formulaire requiert une saisie de date, THE Frontend SHALL afficher un sélecteur de date natif ou un composant de calendrier dédié
11. THE Frontend SHALL maintenir un espacement minimal de 8 pixels CSS entre les bordures de deux éléments interactifs adjacents (boutons, liens, champs de formulaire) afin de prévenir les appuis accidentels sur tablettes
12. THE Frontend SHALL adapter la mise en page de manière fluide entre les points de rupture bureau (largeur minimale 1024 pixels CSS) et tablette (largeur minimale 768 pixels CSS), sans générer de défilement horizontal sur les écrans de tablette

### Exigence 7 : API GraphQL et REST backend

**User Story :** En tant que développeur, je veux une API GraphQL bien structurée complétée par des endpoints REST pour les opérations spécifiques, afin de permettre l'intégration entre le frontend et le backend ainsi que l'extensibilité future.

#### Critères d'acceptation

1. THE Backend SHALL exposer un Schéma_GraphQL couvrant les opérations de gestion des patients, les consultations et les recommandations cliniques, défini selon une approche code-first avec Strawberry, les types Python servant de source de vérité pour le schéma GraphQL
2. THE Backend SHALL exposer des mutations GraphQL pour toutes les opérations d'écriture sur les Dossier_Patient (création, modification, mise à jour du Statut_Prise_En_Charge) et des requêtes GraphQL pour toutes les opérations de lecture
3. WHEN le Pipeline_Multi_Agents passe d'une étape de traitement à la suivante, THE Backend SHALL émettre un événement via une souscription GraphQL permettant au Frontend de recevoir les mises à jour de progression en temps réel
4. THE Backend SHALL authentifier chaque requête GraphQL et chaque requête REST conformément aux mécanismes définis dans l'Exigence 8 (Authentification et autorisation)
5. THE Backend SHALL limiter la profondeur maximale des requêtes GraphQL à 10 niveaux d'imbrication et rejeter toute requête dépassant cette limite avec un message d'erreur explicite
6. THE Backend SHALL limiter la complexité maximale des requêtes GraphQL à une valeur configurable (valeur par défaut : 100 points de complexité) et rejeter toute requête dépassant cette limite avec un message d'erreur explicite
7. WHERE l'environnement est le développement, THE Backend SHALL activer l'introspection du Schéma_GraphQL ; WHERE l'environnement est la production, THE Backend SHALL désactiver l'introspection du Schéma_GraphQL
8. THE Backend SHALL exposer des endpoints REST pour : (a) le chargement de fichiers dans la Base_Connaissances (multipart/form-data), (b) le bilan de santé du service (health check), et (c) la documentation Swagger/OpenAPI
9. WHEN une requête GraphQL échoue en raison d'une erreur de validation, THE Backend SHALL retourner une réponse GraphQL conforme à la spécification GraphQL avec un tableau errors contenant un message descriptif et la localisation du champ invalide
10. IF une requête API (GraphQL ou REST) échoue en raison d'une erreur interne, THEN THE Backend SHALL journaliser l'erreur complète et retourner un identifiant de corrélation dans la réponse
11. THE Backend SHALL sérialiser les réponses GraphQL et REST au format JSON
12. FOR ALL objets JSON valides sérialisés par le Backend, la désérialisation puis la re-sérialisation SHALL produire un objet équivalent à l'original (propriété aller-retour)
13. THE Backend SHALL versionner l'API REST en utilisant un préfixe de chemin (par exemple /api/v1/) afin de permettre l'évolution de l'API tout en maintenant la compatibilité avec les clients existants
14. THE Backend SHALL exposer les endpoints d'authentification (connexion, déconnexion, rafraîchissement de jeton, changement de mot de passe) exclusivement via l'API REST et non via GraphQL

#### Documentation Swagger/OpenAPI

15. WHERE l'environnement est le développement, THE Backend SHALL générer automatiquement une documentation Swagger/OpenAPI 3.0 accessible à l'URL /api/docs, couvrant tous les endpoints REST avec leurs schémas de requête et de réponse, les codes d'erreur et les exigences d'authentification
16. WHERE l'environnement est la production, THE Backend SHALL désactiver l'interface Swagger UI et l'endpoint /api/docs afin de ne pas exposer la surface d'attaque de l'API

### Exigence 8 : Authentification et autorisation

**User Story :** En tant qu'administrateur hospitalier, je veux contrôler l'accès à l'application selon les rôles, afin de protéger les données sensibles des patients.

#### Critères d'acceptation

1. WHEN un Utilisateur soumet ses identifiants de connexion valides via l'endpoint REST d'authentification, THE Backend SHALL générer un jeton JWT et le retourner au Frontend
2. IF un Utilisateur soumet des identifiants de connexion invalides, THEN THE Backend SHALL retourner un message d'erreur générique sans révéler si le nom d'utilisateur ou le mot de passe est incorrect
3. THE Backend SHALL définir trois rôles : médecin, infirmier et administrateur, chacun avec des permissions distinctes
4. WHILE un Utilisateur possède le rôle médecin ou infirmier, THE Backend SHALL restreindre l'accès aux fonctions de gestion de la Base_Connaissances (ajout, modification, suppression de documents) et de gestion des utilisateurs

#### Matrice des permissions par rôle

- **Médecin** : accès complet à la gestion des patients (création, consultation, modification des Dossier_Patient) ; peut valider et rejeter les Recommandation_Clinique ; peut enregistrer la sortie, le transfert et le décès d'un patient ; peut consulter les journaux d'audit pour ses propres patients
- **Infirmier** : peut créer, consulter et modifier les Dossier_Patient ; peut ajouter des observations cliniques et des résultats d'analyses ; peut déclencher le Pipeline_Multi_Agents ; peut valider et rejeter les Recommandation_Clinique ; NE PEUT PAS enregistrer le décès d'un patient (action réservée au rôle médecin) ; NE PEUT PAS consulter les journaux d'audit complets
- **Administrateur** : dispose de toutes les permissions des rôles médecin et infirmier, PLUS la gestion de la Base_Connaissances (ajout, modification, suppression de documents), la gestion des comptes Utilisateur, la configuration des seuils (Seuil_Similarité, Seuil_Résistance, Seuil_Alerte_Épidémiologique) et la consultation de l'ensemble des journaux d'audit
5. WHEN le Jeton_Accès ET le Jeton_Rafraîchissement sont tous deux expirés ou invalides, THE Backend SHALL rejeter la requête avec un code HTTP 401 et le Frontend SHALL rediriger l'Utilisateur vers la page de connexion

#### Durée de vie des jetons

6. THE Backend SHALL configurer le Jeton_Accès avec une durée de vie de 15 minutes à compter de sa date d'émission
7. THE Backend SHALL configurer le Jeton_Rafraîchissement avec une durée de vie de 7 jours à compter de sa date d'émission
8. WHEN un Jeton_Accès expire, THE Frontend SHALL utiliser le Jeton_Rafraîchissement pour obtenir un nouveau Jeton_Accès sans nécessiter une nouvelle saisie des identifiants de connexion par l'Utilisateur

#### Mécanisme de rafraîchissement des jetons

9. WHEN le Frontend soumet un Jeton_Rafraîchissement valide au endpoint de rafraîchissement, THE Backend SHALL générer un nouveau Jeton_Accès et un nouveau Jeton_Rafraîchissement, invalider le Jeton_Rafraîchissement précédent et retourner les nouveaux jetons au Frontend (rotation systématique)
10. IF un Jeton_Rafraîchissement expiré ou invalide est soumis au endpoint de rafraîchissement, THEN THE Backend SHALL rejeter la requête avec un code HTTP 401, invalider toutes les Sessions actives de l'Utilisateur concerné et le Frontend SHALL rediriger l'Utilisateur vers la page de connexion
11. THE Backend SHALL stocker les Jeton_Rafraîchissement sous forme hachée (SHA-256 au minimum) dans la base de données et le Frontend SHALL stocker le Jeton_Rafraîchissement exclusivement dans un cookie HTTP-only, Secure et SameSite=Strict
12. WHEN un Utilisateur se déconnecte, THE Backend SHALL invalider le Jeton_Rafraîchissement associé à la Session active et ajouter le Jeton_Accès en cours à une liste de révocation jusqu'à son expiration naturelle

#### Création du compte administrateur initial

13. WHEN TropCare est déployé pour la première fois et qu'aucun compte Utilisateur n'existe dans la base de données, THE Backend SHALL créer automatiquement un Compte_Administrateur_Initial avec des identifiants générés aléatoirement (mot de passe de 20 caractères minimum respectant la politique de mot de passe définie dans l'Exigence 11) et les afficher une seule fois dans les journaux sécurisés du déploiement
14. WHEN le Compte_Administrateur_Initial se connecte pour la première fois, THE Backend SHALL exiger le changement immédiat du mot de passe avant d'autoriser toute autre action
15. IF un administrateur tente de supprimer le dernier compte Utilisateur possédant le rôle administrateur, THEN THE Backend SHALL rejeter la suppression et retourner un message d'erreur indiquant qu'au moins un compte administrateur actif est requis

#### Gestion des sessions

16. THE Backend SHALL autoriser un maximum de 3 Sessions actives simultanées par Utilisateur, correspondant à 3 appareils distincts
17. IF un Utilisateur tente de créer une Session au-delà de la limite de 3 Sessions actives simultanées, THEN THE Backend SHALL invalider la Session la plus ancienne et créer la nouvelle Session
18. WHEN un administrateur invalide la Session d'un Utilisateur via l'interface d'administration, THE Backend SHALL révoquer le Jeton_Rafraîchissement et ajouter le Jeton_Accès associé à la liste de révocation, et le Frontend SHALL rediriger l'Utilisateur concerné vers la page de connexion lors de la prochaine requête
19. WHEN un administrateur réinitialise le mot de passe d'un Utilisateur ou verrouille un compte Utilisateur, THE Backend SHALL invalider toutes les Sessions actives de l'Utilisateur concerné
20. THE Backend SHALL vérifier la validité du Jeton_Accès contre la liste de révocation à chaque requête API authentifiée

#### Limitation de débit (Rate Limiting)

21. THE Backend SHALL limiter l'endpoint REST de connexion à un maximum de 10 tentatives par adresse IP par minute
22. THE Backend SHALL limiter l'endpoint du Pipeline_Multi_Agents à un maximum de 20 requêtes par Utilisateur par minute
23. THE Backend SHALL limiter l'API générale (GraphQL et REST) à un maximum de 100 requêtes par Utilisateur par minute
24. IF une limite de débit est dépassée, THEN THE Backend SHALL rejeter la requête avec un code HTTP 429 et inclure un en-tête Retry-After indiquant le nombre de secondes avant que l'Utilisateur puisse soumettre une nouvelle requête

### Exigence 9 : Journalisation et traçabilité

**User Story :** En tant qu'administrateur hospitalier, je veux un historique complet des actions et recommandations, afin de garantir la traçabilité des décisions cliniques.

#### Critères d'acceptation

1. WHEN le Pipeline_Multi_Agents produit une Recommandation_Clinique, THE Backend SHALL journaliser la requête, la réponse complète de chaque agent, les sources RAG utilisées et l'horodatage
2. WHEN un Utilisateur effectue une action d'écriture (création, modification ou suppression) sur un Dossier_Patient, THE Backend SHALL journaliser l'action avec l'identifiant de l'Utilisateur et l'horodatage. Les accès en lecture (consultation/visualisation) sont journalisés séparément conformément à l'Exigence 11 critère 7
3. THE Backend SHALL conserver les journaux pendant une durée minimale de 5 ans conformément aux exigences réglementaires de santé
4. WHEN un administrateur consulte les journaux d'audit, THE Backend SHALL permettre le filtrage par Utilisateur, par patient, par type d'action et par période

### Exigence 10 : Résilience réseau et mode dégradé

**User Story :** En tant que professionnel de santé au Togo, je veux pouvoir continuer à utiliser les fonctions critiques de l'application lors de coupures réseau ou électriques, afin de ne pas interrompre la prise en charge des patients.

#### Critères d'acceptation

1. THE Frontend SHALL maintenir un Cache_Local contenant les Dossier_Patient consultés au cours des dernières 24 heures, permettant la consultation en lecture seule en l'absence de connexion réseau
2. WHEN la connexion réseau est perdue, THE Frontend SHALL basculer automatiquement en mode dégradé dans un délai maximal de 5 secondes et afficher un indicateur visuel permanent informant l'Utilisateur du mode hors ligne
3. WHILE le Frontend fonctionne en mode dégradé, THE Frontend SHALL permettre la création de nouvelles observations cliniques et la saisie de résultats d'analyses, en stockant les opérations dans la File_Synchronisation
4. WHEN la connexion réseau est rétablie, THE Frontend SHALL synchroniser automatiquement les opérations de la File_Synchronisation avec le Backend dans l'ordre chronologique de leur création
5. IF un conflit de données est détecté lors de la synchronisation (modification concurrente du même Dossier_Patient), THEN THE Backend SHALL conserver les deux versions et signaler le conflit à l'Utilisateur pour résolution manuelle
6. WHILE le Frontend fonctionne en mode dégradé, THE Frontend SHALL désactiver les fonctions nécessitant le Pipeline_Multi_Agents et afficher un message indiquant que l'aide à la décision clinique est temporairement indisponible
7. THE Frontend SHALL stocker les données du Cache_Local et de la File_Synchronisation de manière chiffrée sur le poste client en utilisant un algorithme de chiffrement AES-256 ou équivalent, conformément au niveau de chiffrement imposé côté serveur par l'Exigence 11 critère 1

### Exigence 11 : Protection des données personnelles de santé

**User Story :** En tant qu'administrateur hospitalier, je veux garantir la protection des données personnelles de santé des patients, afin de respecter la législation togolaise et les bonnes pratiques de sécurité des données médicales.

#### Critères d'acceptation

1. THE Backend SHALL chiffrer toutes les données personnelles de santé au repos (at rest) en utilisant un algorithme de chiffrement AES-256 ou équivalent
2. THE Backend SHALL chiffrer toutes les communications entre le Frontend et le Backend en utilisant le protocole TLS 1.2 au minimum
3. THE Backend SHALL chiffrer les communications entre le Backend et les services LLM externes en utilisant le protocole TLS 1.2 au minimum
4. THE Backend SHALL anonymiser les données personnelles du patient avant de les transmettre au Pipeline_Multi_Agents, en remplaçant les identifiants directs (nom, prénom, numéro de téléphone, adresse) par des identifiants pseudonymisés
5. WHEN un administrateur crée ou modifie un compte Utilisateur, THE Backend SHALL imposer une politique de mot de passe exigeant au minimum 12 caractères, une majuscule, une minuscule, un chiffre et un caractère spécial
6. THE Backend SHALL verrouiller un compte Utilisateur après 5 tentatives de connexion échouées consécutives et exiger une réinitialisation par un administrateur
7. WHEN un Utilisateur accède en lecture (consultation ou visualisation) à un Dossier_Patient, THE Backend SHALL journaliser l'accès en lecture avec l'identifiant de l'Utilisateur, l'identifiant du patient et l'horodatage, conformément à la loi togolaise n°2019-014 relative à la protection des données à caractère personnel. Les actions d'écriture (création, modification, suppression) sont journalisées séparément conformément à l'Exigence 9 critère 2
8. THE Backend SHALL permettre la suppression ou l'anonymisation des données personnelles d'un patient sur demande légitime, conformément aux droits d'accès et de suppression prévus par la loi n°2019-014

### Exigence 12 : Exigences non-fonctionnelles de performance, disponibilité et accessibilité

**User Story :** En tant qu'administrateur hospitalier, je veux que l'application soit performante, disponible et accessible, afin de garantir une utilisation fiable dans un contexte hospitalier critique.

#### Critères d'acceptation

1. WHEN un agent du Pipeline_Multi_Agents formule une requête au Moteur_RAG, THE Moteur_RAG SHALL retourner les fragments pertinents en moins de 3 secondes
2. THE Frontend SHALL afficher chaque page en moins de 4 secondes sur une connexion réseau de 2 Mbps, représentative des conditions réseau au Togo
3. THE Backend SHALL supporter un minimum de 50 Utilisateurs simultanés sans dégradation des temps de réponse au-delà de 20 % des valeurs nominales. De plus, l'architecture SHALL être conçue pour permettre une mise à l'échelle horizontale supportant jusqu'à 200 Utilisateurs simultanés sans modification architecturale
4. THE Backend SHALL maintenir une disponibilité minimale de 99 % mesurée sur une base mensuelle, hors fenêtres de maintenance planifiées communiquées 48 heures à l'avance
5. IF le Backend détecte une défaillance d'un composant critique (base de données, service LLM), THEN THE Backend SHALL basculer sur un mécanisme de reprise (retry avec backoff exponentiel, 3 tentatives maximum) avant de signaler l'indisponibilité
6. THE Frontend SHALL respecter les critères d'accessibilité WCAG 2.1 niveau AA, incluant le contraste des couleurs (ratio minimal 4.5:1 pour le texte normal), la navigation au clavier et la compatibilité avec les lecteurs d'écran
7. THE Backend SHALL effectuer une sauvegarde complète automatique de la base de données toutes les 24 heures, avec une rétention minimale de 30 jours. De plus, THE Backend SHALL effectuer une sauvegarde continue des journaux de transactions (WAL/transaction log shipping) afin de garantir un objectif de point de reprise (RPO) maximal d'une heure de perte de données

### Exigence 13 : Structure du projet

**User Story :** En tant que développeur, je veux une structure de projet claire et modulaire avec un environnement de développement local reproductible, afin de faciliter le développement, la maintenance et l'intégration continue.

#### Critères d'acceptation

1. THE Frontend SHALL être organisé en un projet Next.js avec une séparation claire entre les composants d'interface, les services API (Apollo Client ou urql pour GraphQL), les types et les utilitaires
2. THE Backend SHALL être organisé en un projet Python avec FastAPI, avec une séparation claire entre les routes API (GraphQL via Strawberry et REST), les services métier, les agents LLM, le moteur RAG et les modèles de données
3. THE Backend SHALL utiliser un fichier de configuration pour les paramètres d'environnement (clés API, seuils, connexions base de données, URL Amazon OpenSearch Service, URL Amazon S3) sans valeurs codées en dur dans le code source
4. THE Backend SHALL inclure un fichier de dépendances (requirements.txt ou pyproject.toml) listant toutes les bibliothèques requises avec leurs versions
5. THE Frontend SHALL inclure un fichier package.json listant toutes les dépendances avec leurs versions
6. THE Projet SHALL inclure un fichier docker-compose.yml à la racine du dépôt définissant les services de développement local : frontend (Next.js), backend (FastAPI), base de données relationnelle, et LocalStack 4.14.0 pour l'émulation des services AWS (Amazon OpenSearch Service, Amazon S3)
7. THE Projet SHALL inclure un fichier docker-compose.prod.yml ou une configuration de déploiement équivalente définissant les services de production avec les paramètres de sécurité appropriés (variables d'environnement sans secrets codés en dur, images Docker taguées avec des versions fixes)
8. WHEN un développeur exécute la commande docker compose up à partir de la racine du dépôt avec le fichier docker-compose.yml, THE Environnement_Local SHALL démarrer l'ensemble des services (frontend, backend, base de données, LocalStack) et être opérationnel en moins de 5 minutes sur une connexion réseau standard
9. THE Projet SHALL configurer LocalStack 4.14.0 pour émuler Amazon OpenSearch Service et Amazon S3, de sorte que le Backend puisse exécuter l'intégralité de ses fonctionnalités RAG et de stockage de documents sans accès à AWS en environnement de développement
10. IF un service défini dans docker-compose.yml ne démarre pas correctement, THEN Docker Compose SHALL afficher les journaux d'erreur du service concerné et retourner un code de sortie non nul
11. THE Backend SHALL utiliser Alembic (ou un outil équivalent) pour la gestion des migrations de schéma de base de données, avec des scripts de migration versionnés stockés dans le dépôt