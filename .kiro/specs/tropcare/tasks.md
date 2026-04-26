# Plan d'Implémentation : TropCare

## Vue d'ensemble

Ce plan organise l'implémentation de TropCare en phases incrémentales. Chaque phase construit sur la précédente, en commençant par l'infrastructure et la structure du projet, puis les couches de données, l'authentification, les services métier, le pipeline LLM, le moteur RAG, le frontend et enfin l'intégration finale. Les tests de propriété (Hypothesis côté Python, fast-check côté TypeScript) accompagnent chaque composant.

## Tâches

- [x] 1. Infrastructure et structure du projet
  - [x] 1.1 Créer la structure de répertoires du projet
    - Créer `docker-compose.yml` à la racine avec les services : `frontend` (Next.js), `backend` (FastAPI), `db` (PostgreSQL 16-alpine), `localstack` (4.14.0)
    - Créer `backend/pyproject.toml` avec les dépendances : FastAPI, Strawberry, SQLAlchemy, Alembic, slowapi, PyJWT, cryptography, hypothesis, pytest, httpx, boto3, opensearch-py, python-multipart
    - Créer `frontend/package.json` avec les dépendances : Next.js, Apollo Client ou urql, graphql, fast-check, vitest, @testing-library/react
    - Créer `backend/Dockerfile.dev` et `frontend/Dockerfile.dev`
    - Créer `scripts/localstack-init.sh` pour initialiser le bucket S3 `tropcare-documents` et le domaine OpenSearch `tropcare-knowledge`
    - Créer `backend/app/config.py` pour la configuration centralisée via variables d'environnement (DATABASE_URL, OPENSEARCH_URL, S3_ENDPOINT_URL, JWT keys, seuils, LLM_API_URL, EMBEDDING_MODEL)
    - Créer le répertoire `secrets/` avec un script de génération des clés RSA JWT (`jwt_private.pem`, `jwt_public.pem`)
    - _Exigences : 13.1, 13.2, 13.3, 13.4, 13.5, 13.6, 13.9_

  - [x] 1.2 Configurer Alembic et la migration initiale du schéma PostgreSQL
    - Créer `backend/alembic.ini` et `backend/migrations/env.py`
    - Créer la migration initiale `001_initial_schema.py` avec toutes les tables : UTILISATEUR, SESSION, REVOCATION_TOKEN, PATIENT, PATIENT_VERSION, RESULTAT_ANALYSE, OBSERVATION_CLINIQUE, CLASSIFICATION_EPIDEMIO, CATEGORIE_EPIDEMIO, RECOMMANDATION_CLINIQUE (incluant le champ consultation_id unique pour le lien avec le pipeline asynchrone), DOCUMENT_CONNAISSANCES, DONNEES_RAM, SEUIL_CONFIGURATION, JOURNAL_AUDIT, ALERTE_EPIDEMIO, NOTIFICATION
    - Inclure les catégories épidémiologiques par défaut (paludisme, fièvre typhoïde, choléra, méningite, tuberculose, VIH/SIDA, dengue, fièvre de Lassa)
    - Inclure les seuils par défaut (Seuil_Similarité=0.75, Seuil_Résistance=0.30, Seuil_Alerte_Épidémiologique=10)
    - _Exigences : 2.6, 13.11_

  - [x] 1.3 Créer les modèles SQLAlchemy et les enums
    - Créer `backend/app/db/models.py` avec tous les modèles ORM correspondant au schéma ER du design
    - Créer `backend/app/db/enums.py` avec les enums Python : Role, StatutPriseEnCharge, TypeAnalyse, StatutAnalyse, CategorieObservation, NiveauGravite, StatutRecommandation, EtapePipeline, TypeAction
    - Créer `backend/app/db/session.py` pour la gestion des sessions SQLAlchemy (async)
    - _Exigences : 1.6, 1.13, 7.1_

- [x] 2. Point de contrôle — Vérifier l'infrastructure
  - Vérifier que `docker compose up` démarre tous les services correctement
  - Vérifier que la migration Alembic s'applique sans erreur
  - Vérifier que LocalStack initialise S3 et OpenSearch
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.

- [x] 3. Authentification et autorisation
  - [x] 3.1 Implémenter le service d'authentification JWT RS256
    - Créer `backend/app/auth/service.py` avec : génération JWT RS256 (access 15min, refresh 7j), vérification JWT, rotation des refresh tokens, hachage SHA-256 des refresh tokens, liste de révocation des access tokens
    - Créer `backend/app/auth/models.py` pour les schémas Pydantic (LoginRequest, AuthPayload, ChangePasswordRequest)
    - Implémenter la création automatique du Compte_Administrateur_Initial au premier démarrage (mot de passe 20 caractères, changement obligatoire à la première connexion)
    - Implémenter la limite de 3 sessions simultanées avec éviction de la plus ancienne
    - _Exigences : 8.1, 8.6, 8.7, 8.9, 8.10, 8.11, 8.13, 8.14, 8.16, 8.17_

  - [x] 3.2 Implémenter les endpoints REST d'authentification
    - Créer `backend/app/api/auth_routes.py` avec les endpoints : POST `/api/v1/auth/login`, POST `/api/v1/auth/logout`, POST `/api/v1/auth/refresh`, POST `/api/v1/auth/change-password`
    - Implémenter le message d'erreur générique sur identifiants invalides (ne pas révéler si c'est l'email ou le mot de passe)
    - Implémenter le verrouillage de compte après 5 tentatives échouées
    - _Exigences : 7.14, 8.1, 8.2, 8.5, 8.12, 11.6_

  - [x] 3.3 Implémenter le middleware d'authentification et d'autorisation
    - Créer `backend/app/auth/middleware.py` pour la vérification JWT sur chaque requête GraphQL et REST
    - Implémenter la vérification contre la liste de révocation à chaque requête
    - Créer `backend/app/auth/permissions.py` avec la matrice des permissions par rôle (médecin, infirmier, administrateur)
    - Implémenter le rejet HTTP 401 quand access token ET refresh token sont expirés/invalides
    - _Exigences : 7.4, 8.3, 8.4, 8.5, 8.20_

  - [x] 3.4 Implémenter la limitation de débit (rate limiting)
    - Créer `backend/app/ratelimit/middleware.py` avec slowapi : 10/IP/min pour login, 20/user/min pour le pipeline, 100/user/min pour l'API générale
    - Implémenter la réponse HTTP 429 avec en-tête Retry-After et corps JSON structuré
    - _Exigences : 8.21, 8.22, 8.23, 8.24_

  - [x] 3.5 Écrire les tests de propriété pour l'authentification
    - [x] 3.5.1 Test de propriété — Message d'erreur générique sur identifiants invalides
      - **Propriété 22 : Message d'erreur générique sur identifiants invalides**
      - **Valide : Exigence 8.2**
    - [x] 3.5.2 Test de propriété — Rotation systématique des refresh tokens
      - **Propriété 23 : Rotation systématique des refresh tokens**
      - **Valide : Exigence 8.9**
    - [x] 3.5.3 Test de propriété — Invalidation de toutes les sessions sur refresh token invalide
      - **Propriété 24 : Invalidation de toutes les sessions sur refresh token invalide**
      - **Valide : Exigence 8.10**
    - [x] 3.5.4 Test de propriété — Stockage haché des refresh tokens
      - **Propriété 25 : Stockage haché des refresh tokens**
      - **Valide : Exigence 8.11**
    - [x] 3.5.5 Test de propriété — Limite de sessions simultanées avec éviction
      - **Propriété 26 : Limite de sessions simultanées avec éviction**
      - **Valide : Exigences 8.16, 8.17**
    - [x] 3.5.6 Test de propriété — Invalidation des sessions sur réinitialisation de mot de passe
      - **Propriété 27 : Invalidation des sessions sur réinitialisation de mot de passe**
      - **Valide : Exigence 8.19**
    - [x] 3.5.7 Test de propriété — Vérification de la liste de révocation
      - **Propriété 28 : Vérification de la liste de révocation**
      - **Valide : Exigence 8.20**
    - [x] 3.5.8 Test de propriété — Protection du dernier compte administrateur
      - **Propriété 29 : Protection du dernier compte administrateur**
      - **Valide : Exigence 8.15**
    - [x] 3.5.9 Test de propriété — Validation de la politique de mot de passe
      - **Propriété 33 : Validation de la politique de mot de passe**
      - **Valide : Exigence 11.5**
    - [x] 3.5.10 Test de propriété — Verrouillage de compte après tentatives échouées
      - **Propriété 34 : Verrouillage de compte après tentatives échouées**
      - **Valide : Exigence 11.6**
    - [x] 3.5.11 Test de propriété — Rejet des requêtes non authentifiées
      - **Propriété 19 : Rejet des requêtes non authentifiées**
      - **Valide : Exigence 7.4**
    - [x] 3.5.12 Test de propriété — Limitation de débit avec réponse HTTP 429
      - **Propriété 40 : Limitation de débit avec réponse HTTP 429**
      - **Valide : Exigences 8.21, 8.22, 8.23, 8.24**

- [x] 4. Point de contrôle — Vérifier l'authentification
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.


- [x] 5. Gestion des patients et dossiers médicaux
  - [x] 5.1 Implémenter le repository et le service patient
    - Créer `backend/app/patients/repository.py` avec les opérations CRUD via SQLAlchemy (async)
    - Créer `backend/app/patients/service.py` avec : création de patient (validation champs obligatoires, date admission, statut initial), modification avec historique des versions (snapshot JSONB), recherche par nom/identifiant/téléphone, détection de doublons (correspondance sur ≥2 critères parmi nom+prénom insensible casse, date naissance, téléphone)
    - Implémenter la machine à états des transitions de statut (en_attente → en_cours_traitement → sorti_guerison | sorti_contre_avis | transfere | decede) avec rejet INVALID_STATUS_TRANSITION pour les transitions invalides
    - Implémenter le verrouillage en écriture du dossier en cas de décès (sauf administrateurs)
    - Implémenter l'enregistrement de sortie (date, motif), transfert (établissement destination, date, motif) et décès (date/heure)
    - _Exigences : 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 1.10, 1.11, 1.12, 1.13_

  - [x] 5.2 Implémenter les services de données cliniques
    - Créer `backend/app/patients/clinical_service.py` pour : ajout de résultats d'analyses (biologie, imagerie, microbiologie) avec date, type, statut ; ajout d'observations cliniques (examen physique, évolution, note de suivi) avec utilisateur et horodatage
    - _Exigences : 1.7, 1.8_

  - [x] 5.3 Écrire les tests de propriété pour les patients
    - [x] 5.3.1 Test de propriété — Création de patient avec identifiant unique et état initial
      - **Propriété 1 : Création de patient avec identifiant unique et état initial**
      - **Valide : Exigences 1.1, 1.6**
    - [x] 5.3.2 Test de propriété — Rejet des données patient incomplètes
      - **Propriété 2 : Rejet des données patient incomplètes**
      - **Valide : Exigence 1.4**
    - [x] 5.3.3 Test de propriété — Détection de doublons par correspondance multi-critères
      - **Propriété 3 : Détection de doublons par correspondance multi-critères**
      - **Valide : Exigence 1.5**
    - [x] 5.3.4 Test de propriété — Historique des versions après modification
      - **Propriété 4 : Historique des versions après modification**
      - **Valide : Exigence 1.3**
    - [x] 5.3.5 Test de propriété — Recherche patient retourne les correspondances correctes
      - **Propriété 5 : Recherche patient retourne les correspondances correctes**
      - **Valide : Exigence 1.2**
    - [x] 5.3.6 Test de propriété — Transitions de statut patient avec métadonnées
      - **Propriété 6 : Transitions de statut patient avec métadonnées**
      - **Valide : Exigences 1.10, 1.11, 1.12**
    - [x] 5.3.7 Test de propriété — Ajout de données cliniques au dossier patient
      - **Propriété 7 : Ajout de données cliniques au dossier patient**
      - **Valide : Exigences 1.7, 1.8**
    - [x] 5.3.8 Test de propriété — Rejet des transitions de statut patient invalides
      - **Propriété 39 : Rejet des transitions de statut patient invalides**
      - **Valide : Exigence 1.13**

- [x] 6. Épidémiologie et notifications
  - [x] 6.1 Implémenter le service d'épidémiologie
    - Créer `backend/app/epidemiology/service.py` avec : classification des cas par catégorie épidémiologique, registre agrégé par catégorie/période/établissement, gestion des catégories (ajout, modification, désactivation, réactivation), déclenchement d'alertes quand le seuil est atteint
    - Créer `backend/app/epidemiology/repository.py` pour l'accès aux données épidémiologiques
    - _Exigences : 2.1, 2.2, 2.4, 2.6_

  - [x] 6.2 Implémenter le service de notifications
    - Créer `backend/app/notifications/service.py` avec : création de notifications in-app (alertes épidémiologiques), lecture, acquittement individuel et global, persistance jusqu'à acquittement explicite
    - _Exigences : 2.4, 2.5_

  - [x] 6.3 Écrire les tests de propriété pour l'épidémiologie
    - [x] 6.3.1 Test de propriété — Agrégation épidémiologique correcte
      - **Propriété 8 : Agrégation épidémiologique correcte**
      - **Valide : Exigence 2.2**
    - [x] 6.3.2 Test de propriété — Déclenchement d'alerte épidémiologique au seuil
      - **Propriété 9 : Déclenchement d'alerte épidémiologique au seuil**
      - **Valide : Exigence 2.4**
    - [x] 6.3.3 Test de propriété — Gestion des catégories épidémiologiques
      - **Propriété 10 : Gestion des catégories épidémiologiques**
      - **Valide : Exigence 2.6**
    - [x] 6.3.4 Test de propriété — Persistance des notifications jusqu'à acquittement
      - **Propriété 41 : Persistance des notifications jusqu'à acquittement**
      - **Valide : Exigence 2.5**

- [x] 7. Journalisation et audit
  - [x] 7.1 Implémenter le service d'audit
    - Créer `backend/app/audit/service.py` avec : journalisation des actions d'écriture (création, modification, suppression) sur les Dossier_Patient, journalisation des accès en lecture, journalisation des exécutions du pipeline, filtrage par utilisateur/patient/type d'action/période, rétention 5 ans
    - Créer `backend/app/audit/repository.py` pour l'accès aux journaux d'audit
    - Implémenter l'identifiant de corrélation pour chaque requête API
    - _Exigences : 9.1, 9.2, 9.3, 9.4, 11.7_

  - [x] 7.2 Écrire les tests de propriété pour l'audit
    - [x] 7.2.1 Test de propriété — Complétude de la journalisation d'audit
      - **Propriété 30 : Complétude de la journalisation d'audit**
      - **Valide : Exigences 9.1, 9.2, 11.7**
    - [x] 7.2.2 Test de propriété — Filtrage des journaux d'audit
      - **Propriété 31 : Filtrage des journaux d'audit**
      - **Valide : Exigence 9.4**

- [x] 8. Point de contrôle — Vérifier les services métier
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.


- [x] 9. Moteur RAG et base de connaissances
  - [x] 9.1 Implémenter le service RAG (indexation et recherche)
    - Créer `backend/app/rag/service.py` avec : génération d'embeddings via le modèle configurable (défaut `text-embedding-3-small`, dim=1536), recherche k-NN sur OpenSearch avec filtrage par Seuil_Similarité (défaut 0.75, configurable [0.5, 0.95]), retour des fragments avec métadonnées (source, date_publication, catégorie) et score de similarité
    - Créer `backend/app/rag/indexer.py` pour l'indexation des documents dans OpenSearch (création de l'index k-NN avec cosinesimil, HNSW ef_construction=256, m=16)
    - Créer `backend/app/rag/chunker.py` pour le découpage des documents en chunks (512 tokens, overlap 64 tokens, séparateurs paragraphes puis phrases, métadonnées par chunk)
    - _Exigences : 4.1, 4.2, 4.3, 4.4_

  - [x] 9.2 Implémenter le service de gestion de la base de connaissances
    - Créer `backend/app/knowledge/service.py` avec : validation format (PDF, DOCX, TXT, Excel) et taille (≤50 Mo), stockage des fichiers dans S3, extraction de texte (PyPDF2, python-docx, openpyxl), déclenchement de l'indexation RAG, CRUD documents (admin uniquement)
    - Créer l'endpoint REST `POST /api/v1/documents/upload` (multipart/form-data) pour le chargement de fichiers
    - Journaliser l'identifiant de l'administrateur pour chaque chargement
    - _Exigences : 4.5, 4.6, 4.7_

  - [x] 9.3 Écrire les tests de propriété pour le RAG et la base de connaissances
    - [x] 9.3.1 Test de propriété — Filtrage RAG par seuil de similarité
      - **Propriété 14 : Filtrage RAG par seuil de similarité**
      - **Valide : Exigences 4.2, 4.3**
    - [x] 9.3.2 Test de propriété — Validation format et taille des documents
      - **Propriété 15 : Validation format et taille des documents**
      - **Valide : Exigences 4.6, 4.7**

- [x] 10. Pipeline multi-agents LLM et calibration RAM
  - [x] 10.1 Implémenter l'anonymiseur de données patient
    - Créer `backend/app/pipeline/anonymizer.py` avec : remplacement nom/prénom par `PATIENT_<hash_court>`, téléphone par `TEL_XXXXX`, adresse par `ADDR_XXXXX`, identifiant par `ID_<uuid_temporaire>` ; préservation intégrale des données cliniques (symptômes, signes vitaux, résultats d'analyses, antécédents)
    - _Exigence : 11.4_

  - [x] 10.2 Implémenter l'orchestrateur du pipeline et les agents
    - Créer `backend/app/pipeline/orchestrator.py` avec : orchestration séquentielle Agent_Triage → Agent_Diagnostic → Agent_Thérapeutique, timeout individuel 10s par agent, timeout global 30s, émission d'événements de progression (triage, diagnostic, thérapeutique, terminé, erreur), journalisation des incidents de timeout
    - Créer `backend/app/pipeline/agents/triage.py` (Agent_Triage) : classification gravité en 3 niveaux (urgence_critique, urgence_moderee, consultation_standard), appel RAG + LLM
    - Créer `backend/app/pipeline/agents/diagnostic.py` (Agent_Diagnostic) : génération de diagnostics différentiels avec Score_Confiance [0.0, 1.0], filtrage Score_Confiance ≥ 0.3, appel RAG + LLM
    - Créer `backend/app/pipeline/agents/therapeutic.py` (Agent_Thérapeutique) : plan de traitement CAME, vérification résistance antimicrobienne via Données_RAM, appel RAG + LLM
    - Implémenter l'assemblage de la Recommandation_Clinique avec sources documentaires et date RAM
    - _Exigences : 3.1, 3.2, 3.3, 3.4, 3.5, 3.6_

  - [x] 10.3 Implémenter le service de données RAM
    - Créer `backend/app/ram/service.py` avec : interrogation des taux de résistance par couple (pathogène, antibiotique), signalement si taux > Seuil_Résistance (défaut 30%, configurable [10%, 50%]), proposition d'alternative, import/mise à jour des données tabulaires (admin uniquement), date de dernière mise à jour
    - _Exigences : 5.1, 5.2, 5.3, 5.4, 5.5_

  - [x] 10.4 Écrire les tests de propriété pour le pipeline et la calibration RAM
    - [x] 10.4.1 Test de propriété — Orchestration séquentielle du pipeline avec timeouts
      - **Propriété 11 : Orchestration séquentielle du pipeline avec timeouts**
      - **Valide : Exigences 3.1, 3.6**
    - [x] 10.4.2 Test de propriété — Filtrage des diagnostics par Score_Confiance
      - **Propriété 12 : Filtrage des diagnostics par Score_Confiance**
      - **Valide : Exigence 3.3**
    - [x] 10.4.3 Test de propriété — Disposition des recommandations cliniques (validation/rejet)
      - **Propriété 13 : Disposition des recommandations cliniques (validation/rejet)**
      - **Valide : Exigences 3.9, 3.10**
    - [x] 10.4.4 Test de propriété — Signalement de résistance antimicrobienne
      - **Propriété 16 : Signalement de résistance antimicrobienne**
      - **Valide : Exigence 5.2**
    - [x] 10.4.5 Test de propriété — Anonymisation des données patient avant envoi au LLM
      - **Propriété 32 : Anonymisation des données patient avant envoi au LLM**
      - **Valide : Exigence 11.4**

- [x] 11. Point de contrôle — Vérifier le pipeline et le RAG
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.


- [x] 12. API GraphQL et REST backend
  - [x] 12.1 Implémenter le schéma GraphQL (Strawberry code-first)
    - Créer `backend/app/graphql/schema.py` avec les types Strawberry correspondant au schéma GraphQL du design : Patient, ResultatAnalyse, ObservationClinique, RecommandationClinique, DiagnosticDifferentiel, PlanTraitement, etc.
    - Implémenter les queries : patient, rechercherPatients (pagination Relay), doublonsPotentiels, statistiquesEpidemio, categoriesEpidemio, alertesEpidemio, recommandation, recommandationsPatient, recommandationParConsultation, documentsConnaissances, donneesRAM, notifications, utilisateurs, journauxAudit, seuilsConfiguration, moi
    - Implémenter les mutations : creerPatient, modifierPatient, ajouterResultatAnalyse, ajouterObservation, enregistrerSortie, enregistrerTransfert, enregistrerDeces, classifierCasEpidemio, soumettreConsultation, validerRecommandation, rejeterRecommandation, supprimerDocument, importerDonneesRAM, gestion catégories épidémiologiques, gestion utilisateurs, modifierSeuil, acquitterNotification, synchroniserOperations
    - Implémenter les souscriptions : progressionPipeline, alerteEpidemio, nouvelleNotification
    - _Exigences : 7.1, 7.2, 7.3, 7.11_

  - [x] 12.2 Implémenter les protections GraphQL et les endpoints REST
    - Implémenter la limitation de profondeur (max 10 niveaux) et de complexité (max 100 points, configurable) des requêtes GraphQL
    - Implémenter l'introspection conditionnelle (activée en dev, désactivée en prod)
    - Créer l'endpoint REST `GET /api/v1/health` (health check)
    - Configurer Swagger/OpenAPI 3.0 à `/api/docs` (activé en dev, désactivé en prod)
    - Implémenter le versionnement REST avec préfixe `/api/v1/`
    - Implémenter le format d'erreur GraphQL conforme à la spécification (tableau `errors` avec message, localisation, extensions code + correlation_id)
    - Implémenter le format d'erreur REST (code HTTP + JSON avec code, message, correlation_id)
    - _Exigences : 7.5, 7.6, 7.7, 7.8, 7.9, 7.10, 7.13, 7.15, 7.16_

  - [x] 12.3 Écrire les tests de propriété pour l'API
    - [x] 12.3.1 Test de propriété — Aller-retour sérialisation JSON
      - **Propriété 18 : Aller-retour sérialisation JSON**
      - **Valide : Exigence 7.12**
    - [x] 12.3.2 Test de propriété — Limitation de profondeur et complexité GraphQL
      - **Propriété 20 : Limitation de profondeur et complexité GraphQL**
      - **Valide : Exigences 7.5, 7.6**
    - [x] 12.3.3 Test de propriété — Format d'erreur GraphQL conforme à la spécification
      - **Propriété 21 : Format d'erreur GraphQL conforme à la spécification**
      - **Valide : Exigence 7.9**
    - [x] 12.3.4 Test de propriété — Contrôle d'accès basé sur les rôles
      - **Propriété 17 : Contrôle d'accès basé sur les rôles**
      - **Valide : Exigences 4.5, 5.5, 8.4**

- [x] 13. Point de contrôle — Vérifier l'API backend complète
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.

- [x] 14. Frontend — Structure et authentification
  - [x] 14.1 Configurer le projet Next.js et le client GraphQL
    - Configurer Next.js avec TypeScript, Apollo Client ou urql pour GraphQL
    - Créer le provider d'authentification (`AuthProvider`) : stockage access token en mémoire, refresh token en cookie HttpOnly, rafraîchissement automatique à l'expiration, redirection vers la page de connexion quand les deux tokens sont expirés
    - Créer la page de connexion avec formulaire email/mot de passe
    - Créer la page de changement de mot de passe obligatoire (première connexion admin)
    - Configurer la langue française comme langue unique de l'interface
    - _Exigences : 6.6, 8.1, 8.5, 8.8, 13.1_

  - [x] 14.2 Implémenter les composants de gestion des patients
    - Créer `PatientForm` : formulaire d'enregistrement avec validation des champs obligatoires (nom, prénom, date_naissance, sexe, motif_consultation), détection de doublons avec avertissement et confirmation, clavier numérique pour téléphone/dosage/constantes, sélecteur de date natif pour les dates
    - Créer `PatientRecord` : vue consolidée du Dossier_Patient (résultats d'analyses, observations cliniques, historique traitements), navigation par balayage horizontal entre fiches patient
    - Créer la recherche de patients (par nom, identifiant, téléphone)
    - Créer les formulaires de sortie, transfert et décès
    - _Exigences : 1.5, 1.9, 6.1, 6.10_

  - [x] 14.3 Implémenter les composants du pipeline et des recommandations
    - Créer `ConsultationPanel` : saisie des symptômes, signes vitaux, antécédents ; déclenchement du pipeline
    - Créer `PipelineProgress` : indicateur de progression temps réel via souscription GraphQL (triage → diagnostic → thérapeutique → terminé)
    - Créer `RecommendationView` : affichage triage + diagnostics différentiels + plan de traitement en sections distinctes, sources documentaires cliquables, avertissement IA permanent (« Cette recommandation constitue une aide à la décision clinique... »), boutons Valider/Rejeter avec saisie du motif de rejet
    - _Exigences : 3.7, 3.8, 6.2, 6.3, 6.4_

  - [x] 14.4 Implémenter le tableau de bord épidémiologique et les notifications
    - Créer `EpidemioDashboard` : statistiques de cas par catégorie et période sélectionnée
    - Créer `NotificationPanel` : affichage des notifications in-app (alertes épidémiologiques), acquittement individuel et global, souscription temps réel, persistance jusqu'à acquittement
    - _Exigences : 2.3, 2.5_

  - [x] 14.5 Implémenter le panneau d'administration
    - Créer `AdminPanel` : gestion des utilisateurs (création, modification rôle, réinitialisation mot de passe, invalidation session), gestion de la base de connaissances (upload documents, suppression), configuration des seuils (Seuil_Similarité, Seuil_Résistance, Seuil_Alerte_Épidémiologique), gestion des catégories épidémiologiques, import des données RAM, consultation des journaux d'audit avec filtrage
    - _Exigences : 4.5, 5.5, 8.3, 9.4_

- [x] 15. Frontend — Responsive, tactile et accessibilité
  - [x] 15.1 Implémenter le design responsive et les interactions tactiles
    - Implémenter les points de rupture bureau (≥1024px) et tablette (≥768px) avec mise en page fluide sans défilement horizontal
    - Implémenter l'adaptation portrait/paysage sur tablettes sans perte de contenu ni de fonctionnalité
    - Dimensionner tous les éléments interactifs avec zone de toucher minimale 48x48px CSS (minimum absolu 44x44px), espacement minimal 8px entre éléments interactifs adjacents
    - Implémenter les gestes tactiles : balayage horizontal dans les zones de contenu dédiées (pas aux bords), pinch-to-zoom sur images médicales et documents, pull-to-refresh
    - _Exigences : 6.5, 6.7, 6.8, 6.9, 6.11, 6.12_

  - [x] 15.2 Écrire les tests unitaires d'accessibilité et de responsive
    - Tester le contraste des couleurs (ratio ≥4.5:1 pour texte normal)
    - Tester la navigation au clavier
    - Tester les tailles minimales des zones de toucher
    - _Exigence : 12.6_

- [x] 16. Frontend — Mode dégradé et synchronisation hors ligne
  - [x] 16.1 Implémenter le mode dégradé et le cache local
    - Créer `OfflineIndicator` : détection réseau, bascule mode dégradé en ≤5 secondes, indicateur visuel permanent
    - Créer `SyncManager` : gestion du Cache_Local (IndexedDB chiffré AES-256 via Web Crypto API) avec rétention 24h glissantes, File_Synchronisation pour les opérations hors ligne (observations cliniques, résultats d'analyses), synchronisation automatique dans l'ordre chronologique à la reconnexion, détection et affichage des conflits pour résolution manuelle
    - Désactiver les fonctions Pipeline_Multi_Agents en mode dégradé avec message approprié
    - _Exigences : 10.1, 10.2, 10.3, 10.4, 10.5, 10.6, 10.7_

  - [x] 16.2 Écrire les tests de propriété frontend (fast-check)
    - [x] 16.2.1 Test de propriété — Cache local avec rétention 24 heures
      - **Propriété 35 : Cache local avec rétention 24 heures**
      - **Valide : Exigence 10.1**
    - [x] 16.2.2 Test de propriété — Synchronisation dans l'ordre chronologique
      - **Propriété 36 : Synchronisation dans l'ordre chronologique**
      - **Valide : Exigence 10.4**
    - [x] 16.2.3 Test de propriété — Détection et préservation des conflits de synchronisation
      - **Propriété 37 : Détection et préservation des conflits de synchronisation**
      - **Valide : Exigence 10.5**
    - [x] 16.2.4 Test de propriété — Aller-retour sérialisation JSON (frontend)
      - **Propriété 18 : Aller-retour sérialisation JSON**
      - **Valide : Exigence 7.12**

- [x] 17. Point de contrôle — Vérifier le frontend complet
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.

- [x] 18. Résilience, performance et sécurité
  - [x] 18.1 Implémenter le retry avec backoff exponentiel
    - Créer un utilitaire de retry dans `backend/app/utils/retry.py` : 3 tentatives maximum avec backoff exponentiel pour les appels à la base de données, au service LLM et à OpenSearch
    - Signaler l'indisponibilité uniquement après l'échec de la 3ème tentative
    - _Exigence : 12.5_

  - [x] 18.2 Implémenter le chiffrement et la protection des données
    - Configurer le chiffrement AES-256 au repos pour PostgreSQL (TDE ou applicatif)
    - Configurer le chiffrement SSE-S3 (AES-256) pour les documents S3
    - Vérifier que toutes les communications utilisent TLS 1.2+
    - Implémenter la suppression/anonymisation des données patient sur demande légitime
    - _Exigences : 11.1, 11.2, 11.3, 11.8_

  - [x] 18.3 Implémenter les sauvegardes automatiques
    - Configurer la sauvegarde complète automatique de la base de données toutes les 24h avec rétention 30 jours
    - Configurer la sauvegarde continue des journaux de transactions (WAL) pour un RPO ≤ 1 heure
    - _Exigence : 12.7_

  - [x] 18.4 Écrire le test de propriété pour la résilience
    - [x] 18.4.1 Test de propriété — Retry avec backoff exponentiel
      - **Propriété 38 : Retry avec backoff exponentiel**
      - **Valide : Exigence 12.5**

  - [x] 18.5 Écrire les tests de charge et de performance
    - Tester que le Moteur_RAG retourne les fragments pertinents en moins de 3 secondes (Exigence 12.1)
    - Tester que chaque page du Frontend s'affiche en moins de 4 secondes sur une connexion de 2 Mbps (Exigence 12.2)
    - Tester que le Backend supporte 50 utilisateurs simultanés sans dégradation des temps de réponse au-delà de 20 % (Exigence 12.3)
    - Tester que la recherche patient retourne les résultats en moins de 2 secondes (Exigence 1.2)
    - Outils recommandés : Locust ou k6 pour les tests de charge backend, Lighthouse pour les performances frontend
    - _Exigences : 1.2, 12.1, 12.2, 12.3_

- [x] 19. Intégration finale et câblage
  - [x] 19.1 Câbler tous les composants backend
    - Créer `backend/app/main.py` : initialiser FastAPI, monter le schéma GraphQL Strawberry, monter les routes REST (auth, upload, health), appliquer les middlewares (auth, rate limiting, CORS), exécuter `alembic upgrade head` au démarrage, créer le Compte_Administrateur_Initial si nécessaire
    - Configurer les souscriptions WebSocket pour le pipeline et les notifications
    - _Exigences : 7.1, 7.8, 13.2_

  - [x] 19.2 Câbler le frontend avec le backend
    - Configurer Apollo Client / urql avec les URLs GraphQL et REST depuis les variables d'environnement
    - Configurer les souscriptions WebSocket
    - Vérifier le flux complet : connexion → création patient → consultation → pipeline → recommandation → validation/rejet
    - _Exigences : 6.1, 6.2, 6.3, 6.4, 13.1_

  - [x] 19.3 Configurer docker-compose.prod.yml
    - Créer `docker-compose.prod.yml` avec les paramètres de production : images taguées avec versions fixes, variables d'environnement sans secrets codés en dur, introspection GraphQL désactivée, Swagger désactivé, replicas OpenSearch ≥ 1
    - _Exigences : 13.7_

  - [x] 19.4 Écrire les tests d'intégration de bout en bout
    - Tester le flux complet de consultation clinique (soumission → pipeline → recommandation → validation)
    - Tester le flux d'authentification complet (login → refresh → logout)
    - Tester le flux d'upload de document et d'indexation RAG
    - _Exigences : 3.1, 7.3, 4.4_

- [x] 20. Point de contrôle final — Validation complète
  - S'assurer que tous les tests passent, poser des questions à l'utilisateur si nécessaire.
  - Vérifier que `docker compose up` démarre l'ensemble des services et que l'application est opérationnelle.

## Notes

- Les tâches marquées avec `*` sont optionnelles et peuvent être ignorées pour un MVP plus rapide
- Chaque tâche référence les exigences spécifiques pour la traçabilité
- Les points de contrôle assurent une validation incrémentale
- Les tests de propriété valident les propriétés de correction universelles (Hypothesis côté Python, fast-check côté TypeScript)
- Les tests unitaires valident les exemples spécifiques et les cas limites
- Backend : Python + FastAPI + Strawberry + SQLAlchemy + Alembic + Hypothesis + pytest
- Frontend : Next.js + TypeScript + Apollo Client/urql + fast-check + Vitest
