# Document de Conception — TropCare

## Vue d'ensemble

TropCare est une application hospitalière pour les établissements de santé du Togo, combinant la gestion des patients épidémiologiques avec un pipeline multi-agents LLM couplé à un moteur RAG. L'architecture suit un modèle client-serveur avec un frontend Next.js communiquant via GraphQL (et REST pour les fichiers) avec un backend Python FastAPI. Les recommandations cliniques sont générées par un pipeline séquentiel de trois agents LLM enrichis par une base de connaissances vectorielle hébergée sur Amazon OpenSearch Service.

### Décisions architecturales clés

| Décision | Choix | Justification |
|----------|-------|---------------|
| API principale | GraphQL (Strawberry) | Flexibilité des requêtes, souscriptions temps réel pour le pipeline |
| API secondaire | REST (FastAPI natif) | Upload fichiers (multipart), health check, Swagger |
| Base vectorielle | Amazon OpenSearch Service (k-NN) | Recherche vectorielle native, similarité cosinus, scalable |
| Stockage documents | Amazon S3 | Stockage objet scalable pour PDF/DOCX/Excel |
| Émulation locale | LocalStack 4.14.0 | Développement sans accès AWS, émulation OpenSearch + S3 |
| Authentification | JWT RS256 (access 15min + refresh 7j) | Asymétrique, rotation des refresh tokens |
| Limitation de débit | slowapi (FastAPI) | Protection contre les abus, limites par IP et par utilisateur |
| Migrations BDD | Alembic | Gestion versionnée des migrations de schéma PostgreSQL |
| Chiffrement | AES-256 (repos) + TLS 1.2 (transit) | Conformité loi togolaise n°2019-014 |

### Diagramme d'architecture haut niveau

```mermaid
graph TB
    subgraph "Frontend — Next.js"
        UI[Interface Utilisateur]
        AC[Apollo Client / urql]
        CL[Cache Local & File Sync]
    end

    subgraph "Backend — FastAPI"
        GQL[API GraphQL<br/>Strawberry]
        REST[API REST<br/>Upload / Health / Swagger]
        AUTH[Module Auth<br/>JWT]
        
        subgraph "Pipeline Multi-Agents"
            AT[Agent Triage]
            AD[Agent Diagnostic]
            ATH[Agent Thérapeutique]
        end
        
        RAG[Moteur RAG]
        SVC[Services Métier<br/>Patients, Épidémio, Audit]
    end

    subgraph "Données"
        DB[(PostgreSQL<br/>Patients, Utilisateurs,<br/>RAM tabulaire, Audit)]
        OS[(Amazon OpenSearch<br/>Index k-NN<br/>Embeddings)]
        S3[(Amazon S3<br/>Documents PDF,<br/>DOCX, Excel)]
    end

    subgraph "Externe"
        LLM[Service LLM<br/>API externe]
    end

    UI --> AC
    UI --> CL
    AC -->|GraphQL| GQL
    AC -->|REST| REST
    GQL --> AUTH
    REST --> AUTH
    AUTH --> SVC
    SVC --> DB
    GQL -->|Souscriptions WebSocket| AT
    AT --> AD --> ATH
    AT & AD & ATH --> RAG
    ATH -->|Données RAM tabulaires| DB
    RAG --> OS
    REST -->|Upload fichiers| S3
    AT & AD & ATH -->|Appels LLM<br/>TLS 1.2| LLM
```

## Architecture

### Architecture en couches

L'application suit une architecture en couches avec séparation stricte des responsabilités :

```mermaid
graph LR
    subgraph "Couche Présentation"
        FE[Next.js Frontend]
    end
    
    subgraph "Couche API"
        GQLR[GraphQL Router]
        RESTR[REST Router]
    end
    
    subgraph "Couche Métier"
        PS[PatientService]
        ES[EpidemiologyService]
        PAS[PipelineAgentService]
        RAGS[RAGService]
        AUTHS[AuthService]
        ADS[AuditService]
        KBS[KnowledgeBaseService]
    end
    
    subgraph "Couche Accès Données"
        REPO[Repositories<br/>SQLAlchemy]
        OSC[OpenSearch Client]
        S3C[S3 Client]
        LLMC[LLM Client]
    end
    
    subgraph "Infrastructure"
        PG[(PostgreSQL)]
        OSS[(OpenSearch)]
        S3S[(S3)]
        LLMS[LLM API]
    end
    
    FE --> GQLR & RESTR
    GQLR & RESTR --> PS & ES & PAS & RAGS & AUTHS & ADS & KBS
    PS & ES & ADS & AUTHS --> REPO
    RAGS --> OSC
    KBS --> S3C
    PAS --> LLMC
    REPO --> PG
    OSC --> OSS
    S3C --> S3S
    LLMC --> LLMS
```

### Flux de données principal — Consultation clinique (asynchrone)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant FE as Frontend
    participant GQL as API GraphQL
    participant AUTH as Auth
    participant PIPE as Pipeline
    participant AT as Agent Triage
    participant AD as Agent Diagnostic
    participant ATH as Agent Thérapeutique
    participant RAG as Moteur RAG
    participant OS as OpenSearch
    participant DB as PostgreSQL
    participant LLM as Service LLM

    U->>FE: Soumet symptômes + données cliniques
    FE->>GQL: Mutation soumettreConsultation
    GQL->>AUTH: Vérification JWT
    AUTH-->>GQL: OK
    GQL->>PIPE: Lancer pipeline (asynchrone)
    GQL-->>FE: ConsultationLancee { consultationId, message }
    FE->>GQL: Souscription progressionPipeline(consultationId)
    
    Note over PIPE: Étape 1 — Triage (≤10s)
    PIPE->>FE: Souscription: étape=triage
    PIPE->>AT: Données anonymisées
    AT->>RAG: Requête contextuelle
    RAG->>OS: Recherche k-NN (cosinus ≥ 0.75)
    OS-->>RAG: Fragments pertinents
    RAG-->>AT: Contexte enrichi
    AT->>LLM: Prompt + contexte
    LLM-->>AT: Classification gravité
    AT-->>PIPE: Résultat triage

    Note over PIPE: Étape 2 — Diagnostic (≤10s)
    PIPE->>FE: Souscription: étape=diagnostic
    PIPE->>AD: Triage + données
    AD->>RAG: Requête diagnostique
    RAG->>OS: Recherche k-NN
    OS-->>RAG: Fragments
    RAG-->>AD: Contexte
    AD->>LLM: Prompt + contexte
    LLM-->>AD: Diagnostics différentiels + scores
    AD-->>PIPE: Diagnostics (Score_Confiance ≥ 0.3)

    Note over PIPE: Étape 3 — Thérapeutique (≤10s)
    PIPE->>FE: Souscription: étape=thérapeutique
    PIPE->>ATH: Diagnostics + données
    ATH->>RAG: Requête thérapeutique
    RAG->>OS: Recherche k-NN
    OS-->>RAG: Fragments CAME + OMS
    ATH->>DB: Données RAM tabulaires
    DB-->>ATH: Taux résistance
    ATH->>LLM: Prompt + contexte + RAM
    LLM-->>ATH: Plan traitement
    ATH-->>PIPE: Recommandation complète

    PIPE->>DB: Sauvegarder RecommandationClinique
    PIPE->>FE: Souscription: étape=terminé (avec consultationId)
    
    Note over FE: Le frontend récupère le résultat via la query
    FE->>GQL: Query recommandationParConsultation(consultationId)
    GQL->>DB: Charger recommandation
    GQL-->>FE: RecommandationClinique avec sources
    FE->>U: Affichage triage + diagnostics + traitement
    
    U->>FE: Valider / Rejeter
    FE->>GQL: Mutation validerRecommandation / rejeterRecommandation
    GQL->>DB: Associer au Dossier_Patient + audit
```

## Composants et Interfaces

### Frontend (Next.js)

| Composant | Responsabilité |
|-----------|---------------|
| `PatientForm` | Formulaire d'enregistrement patient avec validation des champs obligatoires et détection de doublons |
| `PatientRecord` | Vue consolidée du Dossier_Patient (analyses, observations, traitements) |
| `ConsultationPanel` | Saisie des symptômes, signes vitaux, antécédents ; déclenchement du pipeline |
| `RecommendationView` | Affichage triage + diagnostics + traitement avec avertissement IA, boutons Valider/Rejeter |
| `PipelineProgress` | Indicateur de progression temps réel via souscription GraphQL |
| `EpidemioDashboard` | Tableau de bord épidémiologique avec statistiques par catégorie et période |
| `OfflineIndicator` | Détection réseau, bascule mode dégradé, indicateur visuel permanent |
| `SyncManager` | Gestion du Cache_Local (IndexedDB chiffré AES-256) et de la File_Synchronisation |
| `AuthProvider` | Gestion JWT, rafraîchissement automatique, stockage refresh token en cookie HttpOnly |
| `AdminPanel` | Gestion utilisateurs, seuils, base de connaissances, journaux d'audit |
| `NotificationPanel` | Affichage des notifications in-app (alertes épidémiologiques), acquittement, souscription temps réel |

### Backend (FastAPI + Strawberry)

| Module | Responsabilité |
|--------|---------------|
| `app.graphql.schema` | Définition du schéma GraphQL (types, queries, mutations, subscriptions) |
| `app.api.rest` | Endpoints REST : upload fichiers, health check, Swagger |
| `app.auth.service` | Authentification JWT, rotation refresh tokens, liste de révocation, gestion sessions |
| `app.auth.middleware` | Middleware d'authentification pour GraphQL et REST |
| `app.patients.service` | CRUD Dossier_Patient, historique versions, gestion statuts |
| `app.patients.repository` | Accès données patients via SQLAlchemy |
| `app.epidemiology.service` | Classification épidémiologique, registre agrégé, alertes |
| `app.pipeline.orchestrator` | Orchestration séquentielle des 3 agents avec timeouts (10s/agent, 30s total) |
| `app.pipeline.agents.triage` | Agent_Triage : classification gravité (critique, modérée, standard) |
| `app.pipeline.agents.diagnostic` | Agent_Diagnostic : diagnostics différentiels avec Score_Confiance |
| `app.pipeline.agents.therapeutic` | Agent_Thérapeutique : plan traitement CAME + vérification RAM |
| `app.pipeline.anonymizer` | Anonymisation des données patient avant envoi au LLM |
| `app.rag.service` | Moteur RAG : génération embeddings, recherche k-NN, filtrage par seuil |
| `app.rag.indexer` | Indexation documents (PDF, DOCX, TXT, Excel) dans OpenSearch |
| `app.rag.chunker` | Découpage des documents en fragments avec métadonnées |
| `app.knowledge.service` | Gestion base de connaissances : CRUD documents, stockage S3 |
| `app.ram.service` | Gestion données RAM tabulaires (taux résistance par pathogène/antibiotique) |
| `app.audit.service` | Journalisation des actions (écriture, lecture, pipeline), rétention 5 ans |
| `app.notifications.service` | Gestion des notifications in-app (création, lecture, acquittement) |
| `app.ratelimit.middleware` | Middleware de limitation de débit (slowapi) : 10/IP/min login, 20/user/min pipeline, 100/user/min général |
| `app.db.migrations` | Scripts de migration Alembic pour le schéma PostgreSQL |
| `app.config` | Configuration centralisée (seuils, connexions, clés API) via variables d'environnement |

### Interfaces entre composants

```python
# Interface du service Pipeline
class PipelineOrchestratorInterface(Protocol):
    async def run_pipeline(
        self,
        patient_data: AnonymizedPatientData,
        symptoms: list[str],
        vital_signs: dict[str, float],
        medical_history: list[str],
        on_progress: Callable[[PipelineStage], Awaitable[None]]
    ) -> ClinicalRecommendation: ...

# Interface du Moteur RAG
class RAGServiceInterface(Protocol):
    async def search(
        self,
        query: str,
        similarity_threshold: float = 0.75,
        max_results: int = 10
    ) -> list[RAGFragment]: ...
    
    async def index_document(
        self,
        document_id: str,
        content: bytes,
        metadata: DocumentMetadata
    ) -> None: ...

# Interface de l'Agent
class AgentInterface(Protocol):
    async def process(
        self,
        context: AgentContext,
        rag_fragments: list[RAGFragment],
        timeout: float = 10.0
    ) -> AgentResult: ...

# Interface d'anonymisation
class AnonymizerInterface(Protocol):
    def anonymize(self, patient_data: PatientData) -> AnonymizedPatientData: ...
    def deanonymize_mapping(self, anonymized: AnonymizedPatientData) -> dict[str, str]: ...
```


## Modèles de Données

### Schéma de base de données relationnelle (PostgreSQL)

```mermaid
erDiagram
    UTILISATEUR {
        uuid id PK
        string nom
        string prenom
        string email UK
        string mot_de_passe_hash
        enum role "medecin | infirmier | administrateur"
        boolean actif
        int tentatives_echouees
        boolean verrouille
        boolean changement_mdp_requis
        timestamp cree_le
        timestamp modifie_le
    }

    SESSION {
        uuid id PK
        uuid utilisateur_id FK
        string refresh_token_hash
        string appareil_info
        timestamp cree_le
        timestamp expire_le
        boolean revoquee
    }

    REVOCATION_TOKEN {
        uuid id PK
        string jeton_acces_jti
        timestamp expire_le
    }

    PATIENT {
        uuid id PK
        string nom
        string prenom
        date date_naissance
        enum sexe "M | F"
        string telephone
        string adresse
        string motif_consultation
        timestamp date_admission
        enum statut_prise_en_charge "en_attente | en_traitement | sorti_guerison | sorti_contre_avis | transfere | decede"
        string etablissement_destination
        string motif_sortie
        timestamp date_sortie
        timestamp date_deces
        boolean verrouille_ecriture
        int version
        timestamp cree_le
        timestamp modifie_le
        uuid cree_par FK
    }

    PATIENT_VERSION {
        uuid id PK
        uuid patient_id FK
        int numero_version
        jsonb donnees_snapshot
        uuid modifie_par FK
        timestamp modifie_le
    }

    RESULTAT_ANALYSE {
        uuid id PK
        uuid patient_id FK
        enum type_analyse "biologie | imagerie | microbiologie"
        string description
        jsonb resultats
        enum statut "en_attente | valide"
        date date_realisation
        uuid enregistre_par FK
        timestamp cree_le
    }

    OBSERVATION_CLINIQUE {
        uuid id PK
        uuid patient_id FK
        enum categorie "examen_physique | evolution | note_suivi"
        text contenu
        uuid utilisateur_id FK
        timestamp horodatage
    }

    CLASSIFICATION_EPIDEMIO {
        uuid id PK
        uuid patient_id FK
        uuid categorie_id FK
        uuid diagnostique_par FK
        timestamp cree_le
    }

    CATEGORIE_EPIDEMIO {
        uuid id PK
        string nom UK
        boolean active
        timestamp cree_le
        timestamp modifie_le
    }

    RECOMMANDATION_CLINIQUE {
        uuid id PK
        uuid patient_id FK
        uuid consultation_id UK
        jsonb resultat_triage
        jsonb diagnostics_differentiels
        jsonb plan_traitement
        jsonb sources_documentaires
        jsonb donnees_ram_utilisees
        timestamp date_ram
        enum statut "en_attente | validee | rejetee"
        uuid validee_par FK
        timestamp date_validation
        string motif_rejet
        timestamp cree_le
    }

    DOCUMENT_CONNAISSANCES {
        uuid id PK
        string nom_fichier
        enum format "pdf | docx | txt | excel"
        int taille_octets
        string s3_key
        string categorie
        date date_publication
        uuid charge_par FK
        timestamp cree_le
        timestamp modifie_le
    }

    DONNEES_RAM {
        uuid id PK
        string pathogene
        string antibiotique
        float taux_resistance
        date date_mise_a_jour
        uuid mis_a_jour_par FK
    }

    SEUIL_CONFIGURATION {
        uuid id PK
        string cle UK
        float valeur
        float valeur_min
        float valeur_max
        uuid modifie_par FK
        timestamp modifie_le
    }

    JOURNAL_AUDIT {
        uuid id PK
        uuid utilisateur_id FK
        enum type_action "lecture | creation | modification | suppression | pipeline | connexion | deconnexion"
        string entite_type
        uuid entite_id
        jsonb details
        string correlation_id
        timestamp horodatage
    }

    ALERTE_EPIDEMIO {
        uuid id PK
        uuid categorie_id FK
        int nombre_cas
        string periode
        timestamp declenchee_le
        boolean lue
    }

    NOTIFICATION {
        uuid id PK
        uuid utilisateur_id FK
        string type
        string titre
        string message
        boolean lue
        boolean acquittee
        string entite_type
        uuid entite_id
        timestamp cree_le
        timestamp acquittee_le
    }

    UTILISATEUR ||--o{ SESSION : "possède"
    UTILISATEUR ||--o{ JOURNAL_AUDIT : "génère"
    UTILISATEUR ||--o{ NOTIFICATION : "reçoit"
    PATIENT ||--o{ PATIENT_VERSION : "historique"
    PATIENT ||--o{ RESULTAT_ANALYSE : "contient"
    PATIENT ||--o{ OBSERVATION_CLINIQUE : "contient"
    PATIENT ||--o{ CLASSIFICATION_EPIDEMIO : "classifié"
    PATIENT ||--o{ RECOMMANDATION_CLINIQUE : "reçoit"
    CATEGORIE_EPIDEMIO ||--o{ CLASSIFICATION_EPIDEMIO : "catégorise"
    CATEGORIE_EPIDEMIO ||--o{ ALERTE_EPIDEMIO : "déclenche"
```

### Machine à états — Statut_Prise_En_Charge du patient

Les transitions de statut du patient suivent une machine à états stricte. Aucune transition inverse n'est autorisée : un patient sorti, transféré ou décédé ne peut revenir à un état antérieur.

```mermaid
stateDiagram-v2
    [*] --> en_attente_consultation: Admission
    en_attente_consultation --> en_cours_traitement: Début traitement
    en_cours_traitement --> sorti_guerison: Sortie guérison
    en_cours_traitement --> sorti_contre_avis: Sortie contre avis médical
    en_cours_traitement --> transfere: Transfert vers autre établissement
    en_cours_traitement --> decede: Décès
    sorti_guerison --> [*]
    sorti_contre_avis --> [*]
    transfere --> [*]
    decede --> [*]
```

Transitions valides :

| État source | États cibles autorisés |
|-------------|------------------------|
| `en_attente_consultation` | `en_cours_traitement` |
| `en_cours_traitement` | `sorti_guerison`, `sorti_contre_avis`, `transfere`, `decede` |
| `sorti_guerison` | *(aucun — état terminal)* |
| `sorti_contre_avis` | *(aucun — état terminal)* |
| `transfere` | *(aucun — état terminal)* |
| `decede` | *(aucun — état terminal)* |

Toute tentative de transition non listée ci-dessus est rejetée avec l'erreur `INVALID_STATUS_TRANSITION` (code `PAT_004`).

### Index OpenSearch (k-NN)

```json
{
  "mappings": {
    "properties": {
      "document_id": { "type": "keyword" },
      "chunk_id": { "type": "keyword" },
      "content": { "type": "text", "analyzer": "french" },
      "embedding": {
        "type": "knn_vector",
        "dimension": 1536,
        "method": {
          "name": "hnsw",
          "space_type": "cosinesimil",
          "engine": "nmslib",
          "parameters": {
            "ef_construction": 256,
            "m": 16
          }
        }
      },
      "metadata": {
        "properties": {
          "source": { "type": "keyword" },
          "category": { "type": "keyword" },
          "publication_date": { "type": "date" },
          "document_name": { "type": "text" }
        }
      }
    }
  },
  "settings": {
    "index": {
      "knn": true,
      "knn.algo_param.ef_search": 256,
      "number_of_shards": 1,
      "number_of_replicas": 0
    }
  }
}
```

> **Note production :** En environnement de production, `number_of_replicas` doit être configuré à ≥ 1 pour garantir la haute disponibilité et la tolérance aux pannes de l'index OpenSearch. La valeur 0 est utilisée uniquement en développement local (LocalStack).

### Types GraphQL principaux

```graphql
# --- Enums ---
enum Role {
  MEDECIN
  INFIRMIER
  ADMINISTRATEUR
}

enum StatutPriseEnCharge {
  EN_ATTENTE
  EN_TRAITEMENT
  SORTI_GUERISON
  SORTI_CONTRE_AVIS
  TRANSFERE
  DECEDE
}

enum TypeAnalyse {
  BIOLOGIE
  IMAGERIE
  MICROBIOLOGIE
}

enum StatutAnalyse {
  EN_ATTENTE
  VALIDE
}

enum CategorieObservation {
  EXAMEN_PHYSIQUE
  EVOLUTION
  NOTE_SUIVI
}

enum NiveauGravite {
  URGENCE_CRITIQUE
  URGENCE_MODEREE
  CONSULTATION_STANDARD
}

enum StatutRecommandation {
  EN_ATTENTE
  VALIDEE
  REJETEE
}

enum EtapePipeline {
  TRIAGE
  DIAGNOSTIC
  THERAPEUTIQUE
  TERMINE
  ERREUR
}

# --- Types ---
type Patient {
  id: ID!
  nom: String!
  prenom: String!
  dateNaissance: Date!
  sexe: String!
  telephone: String
  adresse: String
  motifConsultation: String!
  dateAdmission: DateTime!
  statutPriseEnCharge: StatutPriseEnCharge!
  resultatsAnalyses: [ResultatAnalyse!]!
  observationsCliniques: [ObservationClinique!]!
  recommandations: [RecommandationClinique!]!
  classificationsEpidemio: [ClassificationEpidemio!]!
  version: Int!
  creeLe: DateTime!
  modifieLe: DateTime!
}

type ResultatAnalyse {
  id: ID!
  typeAnalyse: TypeAnalyse!
  description: String!
  resultats: JSON!
  statut: StatutAnalyse!
  dateRealisation: Date!
  enregistrePar: Utilisateur!
  creeLe: DateTime!
}

type ObservationClinique {
  id: ID!
  categorie: CategorieObservation!
  contenu: String!
  utilisateur: Utilisateur!
  horodatage: DateTime!
}

type DiagnosticDifferentiel {
  nom: String!
  scoreConfiance: Float!
  justification: String!
  sourcesDocumentaires: [SourceDocumentaire!]!
}

type PlanTraitement {
  diagnostic: String!
  medicaments: [Medicament!]!
  posologie: String!
  duree: String!
  alertesResistance: [AlerteResistance!]!
  sourcesDocumentaires: [SourceDocumentaire!]!
}

type Medicament {
  nom: String!
  disponibleCAME: Boolean!
  alternative: String
}

type AlerteResistance {
  antibiotique: String!
  pathogene: String!
  tauxResistance: Float!
  seuilResistance: Float!
  alternativeSuggeree: String!
}

type RecommandationClinique {
  id: ID!
  resultatTriage: ResultatTriage!
  diagnosticsDifferentiels: [DiagnosticDifferentiel!]!
  planTraitement: [PlanTraitement!]!
  sourcesDocumentaires: [SourceDocumentaire!]!
  dateRAM: DateTime!
  statut: StatutRecommandation!
  valideePar: Utilisateur
  dateValidation: DateTime
  motifRejet: String
  creeLe: DateTime!
}

type ResultatTriage {
  niveauGravite: NiveauGravite!
  justification: String!
  sourcesDocumentaires: [SourceDocumentaire!]!
}

type SourceDocumentaire {
  documentId: ID!
  nomDocument: String!
  categorie: String!
  datePublication: Date
  scoreSimilarite: Float!
  extrait: String!
}

type ProgressionPipeline {
  consultationId: ID!
  etape: EtapePipeline!
  message: String
  timestamp: DateTime!
}

type Utilisateur {
  id: ID!
  nom: String!
  prenom: String!
  email: String!
  role: Role!
  actif: Boolean!
}

# --- Types de pagination (Relay-style) ---
type PageInfo {
  hasNextPage: Boolean!
  hasPreviousPage: Boolean!
  startCursor: String
  endCursor: String
}

type PatientEdge {
  node: Patient!
  cursor: String!
}

type PatientConnection {
  edges: [PatientEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

type JournalAuditEdge {
  node: JournalAudit!
  cursor: String!
}

type JournalAuditConnection {
  edges: [JournalAuditEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

type DocumentConnaissancesEdge {
  node: DocumentConnaissances!
  cursor: String!
}

type DocumentConnaissancesConnection {
  edges: [DocumentConnaissancesEdge!]!
  pageInfo: PageInfo!
  totalCount: Int!
}

# --- Type pour les notifications ---
type Notification {
  id: ID!
  type: String!
  titre: String!
  message: String!
  lue: Boolean!
  acquittee: Boolean!
  entiteType: String
  entiteId: ID
  creeLe: DateTime!
  acquitteeLe: DateTime
}

type ConsultationLancee {
  consultationId: ID!
  message: String!
}

type CategorieEpidemio {
  id: ID!
  nom: String!
  active: Boolean!
}

type StatistiqueEpidemio {
  categorie: CategorieEpidemio!
  nombreCas: Int!
  periode: String!
}

type AlerteEpidemio {
  id: ID!
  categorie: CategorieEpidemio!
  nombreCas: Int!
  periode: String!
  declencheeLe: DateTime!
}

type DocumentConnaissances {
  id: ID!
  nomFichier: String!
  format: String!
  tailleOctets: Int!
  categorie: String!
  datePublication: Date
  chargePar: Utilisateur!
  creeLe: DateTime!
}

type DonneesRAM {
  id: ID!
  pathogene: String!
  antibiotique: String!
  tauxResistance: Float!
  dateMiseAJour: Date!
}

type JournalAudit {
  id: ID!
  utilisateur: Utilisateur!
  typeAction: String!
  entiteType: String!
  entiteId: ID
  details: JSON
  correlationId: String
  horodatage: DateTime!
}

type SeuilConfiguration {
  cle: String!
  valeur: Float!
  valeurMin: Float!
  valeurMax: Float!
}

type ConflitSynchronisation {
  patientId: ID!
  versionLocale: JSON!
  versionServeur: JSON!
  horodatage: DateTime!
}

# --- Inputs ---
input CreerPatientInput {
  nom: String!
  prenom: String!
  dateNaissance: Date!
  sexe: String!
  telephone: String
  adresse: String
  motifConsultation: String!
}

input ModifierPatientInput {
  nom: String
  prenom: String
  telephone: String
  adresse: String
  motifConsultation: String
}

input AjouterResultatAnalyseInput {
  patientId: ID!
  typeAnalyse: TypeAnalyse!
  description: String!
  resultats: JSON!
  dateRealisation: Date!
}

input AjouterObservationInput {
  patientId: ID!
  categorie: CategorieObservation!
  contenu: String!
}

input SoumettreConsultationInput {
  patientId: ID!
  symptomes: [String!]!
  signesVitaux: JSON!
  antecedents: [String!]
}

input EnregistrerSortieInput {
  patientId: ID!
  statut: StatutPriseEnCharge!
  motif: String!
  etablissementDestination: String
}

input EnregistrerDecesInput {
  patientId: ID!
  dateHeureDeces: DateTime!
}

input CreerUtilisateurInput {
  nom: String!
  prenom: String!
  email: String!
  motDePasse: String!
  role: Role!
}

input ImporterRAMInput {
  pathogene: String!
  antibiotique: String!
  tauxResistance: Float!
}

input FiltreAuditInput {
  utilisateurId: ID
  patientId: ID
  typeAction: String
  dateDebut: DateTime
  dateFin: DateTime
}

# --- Queries ---
type Query {
  # Patients
  patient(id: ID!): Patient
  rechercherPatients(terme: String!, first: Int, after: String, last: Int, before: String): PatientConnection!
  doublonsPotentiels(input: CreerPatientInput!): [Patient!]!
  
  # Épidémiologie
  statistiquesEpidemio(dateDebut: Date!, dateFin: Date!): [StatistiqueEpidemio!]!
  categoriesEpidemio: [CategorieEpidemio!]!
  alertesEpidemio(nonLues: Boolean): [AlerteEpidemio!]!
  
  # Recommandations
  recommandation(id: ID!): RecommandationClinique
  recommandationsPatient(patientId: ID!): [RecommandationClinique!]!
  recommandationParConsultation(consultationId: ID!): RecommandationClinique
  
  # Base de connaissances
  documentsConnaissances(categorie: String, first: Int, after: String, last: Int, before: String): DocumentConnaissancesConnection!
  
  # Données RAM
  donneesRAM(pathogene: String, antibiotique: String): [DonneesRAM!]!
  
  # Notifications
  notificationsNonLues: [Notification!]!
  notifications(first: Int, after: String): [Notification!]!
  
  # Administration
  utilisateurs: [Utilisateur!]!
  journauxAudit(filtre: FiltreAuditInput!, first: Int, after: String, last: Int, before: String): JournalAuditConnection!
  seuilsConfiguration: [SeuilConfiguration!]!
  
  # Profil
  moi: Utilisateur!
}

# --- Mutations ---
type Mutation {
  # Patients
  creerPatient(input: CreerPatientInput!): Patient!
  modifierPatient(id: ID!, input: ModifierPatientInput!): Patient!
  ajouterResultatAnalyse(input: AjouterResultatAnalyseInput!): ResultatAnalyse!
  ajouterObservation(input: AjouterObservationInput!): ObservationClinique!
  enregistrerSortie(input: EnregistrerSortieInput!): Patient!
  enregistrerTransfert(input: EnregistrerSortieInput!): Patient!
  enregistrerDeces(input: EnregistrerDecesInput!): Patient!
  
  # Épidémiologie
  classifierCasEpidemio(patientId: ID!, categorieId: ID!): ClassificationEpidemio!
  
  # Pipeline
  soumettreConsultation(input: SoumettreConsultationInput!): ConsultationLancee!
  validerRecommandation(id: ID!): RecommandationClinique!
  rejeterRecommandation(id: ID!, motif: String!): RecommandationClinique!
  
  # Administration — Base de connaissances
  supprimerDocument(id: ID!): Boolean!
  
  # Administration — Données RAM
  importerDonneesRAM(donnees: [ImporterRAMInput!]!): Int!
  
  # Administration — Catégories épidémiologiques
  ajouterCategorieEpidemio(nom: String!): CategorieEpidemio!
  modifierCategorieEpidemio(id: ID!, nom: String!): CategorieEpidemio!
  desactiverCategorieEpidemio(id: ID!): CategorieEpidemio!
  reactiverCategorieEpidemio(id: ID!): CategorieEpidemio!
  
  # Administration — Utilisateurs
  creerUtilisateur(input: CreerUtilisateurInput!): Utilisateur!
  modifierUtilisateur(id: ID!, role: Role, actif: Boolean): Utilisateur!
  reinitialiserMotDePasse(utilisateurId: ID!): Boolean!
  invaliderSession(sessionId: ID!): Boolean!
  
  # Administration — Seuils
  modifierSeuil(cle: String!, valeur: Float!): SeuilConfiguration!
  
  # Notifications
  acquitterNotification(id: ID!): Notification!
  acquitterToutesNotifications: Boolean!
  
  # Synchronisation (mode dégradé)
  synchroniserOperations(operations: [JSON!]!): [ConflitSynchronisation!]!
}

# --- Subscriptions ---
type Subscription {
  progressionPipeline(consultationId: ID!): ProgressionPipeline!
  alerteEpidemio: AlerteEpidemio!
  nouvelleNotification: Notification!
}
```

### Endpoints REST d'authentification

L'authentification est exposée exclusivement via l'API REST (et non via GraphQL), conformément à l'Exigence 7.14.

| Endpoint | Méthode | Description | Corps de la requête | Réponse |
|----------|---------|-------------|---------------------|---------|
| `/api/v1/auth/login` | POST | Connexion utilisateur | `{ "email": "...", "motDePasse": "..." }` | `{ "accessToken": "...", "utilisateur": { ... } }` + Set-Cookie `refresh_token` (HttpOnly, Secure, SameSite=Strict) |
| `/api/v1/auth/logout` | POST | Déconnexion | — (Authorization: Bearer) | `{ "success": true }` |
| `/api/v1/auth/refresh` | POST | Rafraîchissement du jeton | Cookie `refresh_token` | `{ "accessToken": "..." }` + Set-Cookie nouveau `refresh_token` |
| `/api/v1/auth/change-password` | POST | Changement de mot de passe | `{ "ancienMotDePasse": "...", "nouveauMotDePasse": "..." }` | `{ "success": true }` |

Le type `AuthPayload` est utilisé uniquement dans les réponses REST :

```json
{
  "accessToken": "eyJhbGciOiJSUzI1NiIs...",
  "utilisateur": {
    "id": "uuid",
    "nom": "...",
    "prenom": "...",
    "email": "...",
    "role": "medecin",
    "actif": true
  }
}
```

## Pipeline Multi-Agents LLM

### Architecture du pipeline

Le pipeline suit une orchestration séquentielle stricte : Agent_Triage → Agent_Diagnostic → Agent_Thérapeutique. Chaque agent dispose d'un timeout individuel de 10 secondes, avec un timeout global de 30 secondes.

```mermaid
stateDiagram-v2
    [*] --> Anonymisation
    Anonymisation --> Triage: Données anonymisées
    Triage --> Diagnostic: Gravité classifiée
    Diagnostic --> Therapeutique: Diagnostics filtrés (Score ≥ 0.3)
    Therapeutique --> Assemblage: Plan traitement
    Assemblage --> [*]: Recommandation_Clinique

    state Triage {
        [*] --> RAG_Triage: Requête contextuelle
        RAG_Triage --> LLM_Triage: Contexte enrichi
        LLM_Triage --> Classification: Réponse LLM
        Classification --> [*]: urgence_critique | urgence_moderee | consultation_standard
    }

    state Diagnostic {
        [*] --> RAG_Diag: Requête diagnostique
        RAG_Diag --> LLM_Diag: Contexte enrichi
        LLM_Diag --> Filtrage: Réponse LLM
        Filtrage --> [*]: Diagnostics avec Score_Confiance ≥ 0.3
    }

    state Therapeutique {
        [*] --> RAG_Ther: Requête thérapeutique
        RAG_Ther --> Consultation_RAM: Contexte enrichi
        Consultation_RAM --> LLM_Ther: Contexte + données RAM
        LLM_Ther --> Verification_Resistance: Plan traitement
        Verification_Resistance --> [*]: Plan avec alertes résistance
    }
```

### Anonymisation des données

Avant tout envoi au service LLM, les données patient sont anonymisées :

| Champ original | Remplacement |
|---------------|-------------|
| Nom, Prénom | `PATIENT_<hash_court>` |
| Numéro de téléphone | `TEL_XXXXX` |
| Adresse | `ADDR_XXXXX` |
| Identifiant patient | `ID_<uuid_temporaire>` |

Les données cliniques (symptômes, signes vitaux, résultats d'analyses, antécédents) sont transmises sans modification car elles sont nécessaires au raisonnement clinique.

### Gestion des timeouts

```python
# Pseudo-code de l'orchestrateur
async def run_pipeline(patient_data, symptoms, vital_signs, history, on_progress):
    global_deadline = asyncio.get_event_loop().time() + 30.0
    
    try:
        # Étape 1 — Triage (≤10s)
        await on_progress(PipelineStage.TRIAGE)
        triage_result = await asyncio.wait_for(
            agent_triage.process(context, rag_fragments),
            timeout=10.0
        )
        
        # Étape 2 — Diagnostic (≤10s)
        await on_progress(PipelineStage.DIAGNOSTIC)
        remaining = global_deadline - asyncio.get_event_loop().time()
        diagnostic_result = await asyncio.wait_for(
            agent_diagnostic.process(context_with_triage, rag_fragments),
            timeout=min(10.0, remaining)
        )
        # Filtrage Score_Confiance ≥ 0.3
        filtered = [d for d in diagnostic_result.diagnostics if d.score >= 0.3]
        
        # Étape 3 — Thérapeutique (≤10s)
        await on_progress(PipelineStage.THERAPEUTIQUE)
        remaining = global_deadline - asyncio.get_event_loop().time()
        therapeutic_result = await asyncio.wait_for(
            agent_therapeutic.process(context_with_diagnostics, rag_fragments, ram_data),
            timeout=min(10.0, remaining)
        )
        
        await on_progress(PipelineStage.TERMINE)
        return assemble_recommendation(triage_result, filtered, therapeutic_result)
        
    except asyncio.TimeoutError:
        await on_progress(PipelineStage.ERREUR)
        logger.error("Pipeline timeout", extra={"correlation_id": correlation_id})
        raise PipelineTimeoutError("Le pipeline n'a pas pu produire une recommandation dans le délai imparti")
```

### Vérification de résistance antimicrobienne

L'Agent_Thérapeutique consulte la base de données structurée des Données_RAM pour chaque antibiotique proposé :

1. Interroger `DONNEES_RAM` avec le couple (pathogène, antibiotique)
2. Si `taux_resistance > Seuil_Résistance` (défaut 30%) :
   - Signaler le risque dans `AlerteResistance`
   - Proposer un antibiotique alternatif avec un taux de résistance inférieur
3. Inclure la `date_mise_a_jour` des données RAM dans la recommandation

## Architecture RAG avec OpenSearch

### Pipeline d'indexation

```mermaid
graph LR
    DOC[Document<br/>PDF/DOCX/TXT/Excel] --> VAL[Validation<br/>Format + Taille ≤ 50Mo]
    VAL --> S3[Stockage S3]
    VAL --> EXTRACT[Extraction texte<br/>PyPDF2 / python-docx / openpyxl]
    EXTRACT --> CHUNK[Découpage<br/>Chunks 512 tokens<br/>Overlap 64 tokens]
    CHUNK --> EMB[Génération Embeddings<br/>OpenAI text-embedding-3-small<br/>dim=1536]
    EMB --> IDX[Indexation OpenSearch<br/>Index k-NN]
```

### Modèle d'embedding

Le modèle d'embedding par défaut est **OpenAI `text-embedding-3-small`** (1536 dimensions), choisi pour son rapport coût/performance optimal pour des documents médicaux en français. Le nom du modèle est configurable via la variable d'environnement `EMBEDDING_MODEL` afin de permettre le remplacement par un modèle alternatif (par exemple `text-embedding-3-large` pour une meilleure précision, ou un modèle local pour des contraintes de souveraineté des données).

| Paramètre | Valeur par défaut | Configurable |
|-----------|-------------------|-------------|
| Modèle | `text-embedding-3-small` | Oui (`EMBEDDING_MODEL`) |
| Dimensions | 1536 | Dépend du modèle choisi |
| Coût | ~0.02 $/1M tokens | Variable selon le modèle |

### Pipeline de recherche (requête RAG)

```mermaid
graph LR
    Q[Requête agent] --> QEMB[Embedding requête<br/>dim=1536]
    QEMB --> KNN[Recherche k-NN<br/>OpenSearch]
    KNN --> FILTER[Filtrage<br/>score ≥ Seuil_Similarité<br/>défaut 0.75]
    FILTER --> META[Enrichissement<br/>métadonnées]
    META --> RESULT[Fragments pertinents<br/>+ scores + sources]
```

### Configuration de la recherche k-NN

```python
# Requête OpenSearch k-NN
knn_query = {
    "size": max_results,
    "query": {
        "knn": {
            "embedding": {
                "vector": query_embedding,
                "k": max_results * 2  # Sur-échantillonnage pour filtrage
            }
        }
    },
    "_source": ["content", "metadata", "document_id", "chunk_id"]
}

# Post-filtrage par seuil de similarité
fragments = [
    RAGFragment(
        content=hit["_source"]["content"],
        metadata=hit["_source"]["metadata"],
        similarity_score=hit["_score"],
        document_id=hit["_source"]["document_id"],
        chunk_id=hit["_source"]["chunk_id"]
    )
    for hit in response["hits"]["hits"]
    if hit["_score"] >= similarity_threshold  # Défaut: 0.75
]
```

### Stratégie de découpage (chunking)

| Paramètre | Valeur | Justification |
|-----------|--------|---------------|
| Taille chunk | 512 tokens | Équilibre entre contexte suffisant et précision de la recherche |
| Overlap | 64 tokens | Préservation du contexte aux frontières des chunks |
| Séparateurs | Paragraphes, puis phrases | Respect de la structure documentaire |
| Métadonnées par chunk | source, catégorie, date_publication, position | Traçabilité des sources |

## Authentification et Sécurité

### Flux d'authentification (REST uniquement)

```mermaid
sequenceDiagram
    participant U as Utilisateur
    participant FE as Frontend
    participant BE as Backend (REST)
    participant DB as PostgreSQL

    U->>FE: Email + Mot de passe
    FE->>BE: POST /api/v1/auth/login
    BE->>DB: Vérifier identifiants
    
    alt Identifiants valides
        BE->>DB: Créer Session (max 3 actives)
        BE->>DB: Stocker refresh_token_hash (SHA-256)
        BE-->>FE: 200 { accessToken (JWT RS256, 15min), utilisateur } + Set-Cookie refresh_token (HttpOnly, Secure, SameSite=Strict, 7j)
        FE->>FE: Stocker access_token en mémoire
    else Identifiants invalides
        BE->>DB: Incrémenter tentatives_echouees
        alt 5 tentatives échouées
            BE->>DB: Verrouiller compte
        end
        BE-->>FE: 401 Erreur générique "Identifiants invalides"
    end

    Note over FE,BE: Requêtes authentifiées
    FE->>BE: GraphQL/REST + Authorization: Bearer <access_token>
    BE->>BE: Vérifier JWT (RS256, clé publique) + liste de révocation
    
    Note over FE,BE: Rafraîchissement automatique
    FE->>BE: POST /api/v1/auth/refresh + Cookie refresh_token
    BE->>DB: Vérifier refresh_token_hash
    BE->>DB: Invalider ancien refresh_token
    BE->>DB: Créer nouveau refresh_token_hash
    BE-->>FE: 200 { accessToken } + Set-Cookie nouveau refresh_token

    Note over FE,BE: Déconnexion
    FE->>BE: POST /api/v1/auth/logout + Authorization: Bearer
    BE->>DB: Invalider refresh_token + ajouter access_token à la liste de révocation
    BE-->>FE: 200 { success: true }

    Note over FE,BE: Changement de mot de passe
    FE->>BE: POST /api/v1/auth/change-password + Authorization: Bearer
    BE->>DB: Vérifier ancien mot de passe, mettre à jour
    BE-->>FE: 200 { success: true }
```

### Structure du JWT (Jeton_Accès) — RS256

Le JWT utilise l'algorithme RS256 (RSA Signature with SHA-256), un algorithme asymétrique. Le backend signe les jetons avec une clé privée RSA et les vérifie avec la clé publique correspondante. Cela permet à d'éventuels services tiers de vérifier les jetons sans accès à la clé de signature.

Génération de la paire de clés :
```bash
# Générer la clé privée RSA (2048 bits minimum)
openssl genrsa -out jwt_private.pem 2048
# Extraire la clé publique
openssl rsa -in jwt_private.pem -pubout -out jwt_public.pem
```

```json
{
  "header": {
    "alg": "RS256",
    "typ": "JWT"
  },
  "payload": {
    "sub": "<utilisateur_id>",
    "role": "medecin | infirmier | administrateur",
    "jti": "<identifiant_unique_jeton>",
    "iat": 1700000000,
    "exp": 1700000900,
    "session_id": "<session_id>"
  }
}
```

### Matrice des permissions

| Ressource / Action | Médecin | Infirmier | Administrateur |
|---------------------|---------|-----------|----------------|
| Créer Dossier_Patient | ✅ | ✅ | ✅ |
| Consulter Dossier_Patient | ✅ | ✅ | ✅ |
| Modifier Dossier_Patient | ✅ | ✅ | ✅ |
| Enregistrer sortie/transfert | ✅ | ✅ | ✅ |
| Enregistrer décès | ✅ | ❌ | ✅ |
| Déclencher Pipeline | ✅ | ✅ | ✅ |
| Valider/Rejeter Recommandation | ✅ | ✅ | ✅ |
| Gérer Base_Connaissances | ❌ | ❌ | ✅ |
| Gérer Utilisateurs | ❌ | ❌ | ✅ |
| Configurer Seuils | ❌ | ❌ | ✅ |
| Journaux audit (propres patients) | ✅ | ❌ | ✅ (tous) |
| Gérer catégories épidémiologiques | ❌ | ❌ | ✅ |
| Importer Données RAM | ❌ | ❌ | ✅ |

### Chiffrement

| Couche | Mécanisme | Détail |
|--------|-----------|--------|
| Données au repos (PostgreSQL) | AES-256 | Chiffrement transparent (TDE) ou au niveau applicatif |
| Données au repos (S3) | AES-256 (SSE-S3) | Chiffrement côté serveur S3 |
| Communications Frontend ↔ Backend | TLS 1.2+ | Certificat HTTPS obligatoire |
| Communications Backend ↔ LLM | TLS 1.2+ | Appels API chiffrés |
| Cache local (Frontend) | AES-256 | IndexedDB chiffré via Web Crypto API |
| Refresh token (stockage) | SHA-256 | Hachage avant stockage en base |

### Limitation de débit (Rate Limiting)

La limitation de débit est implémentée via le middleware [slowapi](https://github.com/laurentS/slowapi) pour FastAPI, basé sur la bibliothèque `limits`.

| Endpoint / Catégorie | Limite | Clé de limitation | Code HTTP en cas de dépassement |
|----------------------|--------|--------------------|---------------------------------|
| `POST /api/v1/auth/login` | 10 requêtes / minute | Adresse IP | 429 + en-tête `Retry-After` |
| `soumettreConsultation` (pipeline) | 20 requêtes / minute | Utilisateur authentifié | 429 + en-tête `Retry-After` |
| API générale (GraphQL + REST) | 100 requêtes / minute | Utilisateur authentifié | 429 + en-tête `Retry-After` |

```python
from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, storage_uri="memory://")

# Exemple d'application sur l'endpoint de connexion
@app.post("/api/v1/auth/login")
@limiter.limit("10/minute")
async def login(request: Request, body: LoginRequest):
    ...

# Pour le pipeline, la clé est l'utilisateur authentifié
def get_user_id(request: Request) -> str:
    return request.state.user_id

pipeline_limiter = Limiter(key_func=get_user_id, storage_uri="memory://")
```

En cas de dépassement, la réponse inclut :
- Code HTTP `429 Too Many Requests`
- En-tête `Retry-After` indiquant le nombre de secondes avant la prochaine requête autorisée
- Corps JSON : `{ "error": { "code": "RATE_LIMIT_EXCEEDED", "message": "Limite de débit dépassée. Réessayez dans X secondes.", "retry_after": X } }`

## Mode Dégradé et Synchronisation

### Détection et bascule

```mermaid
stateDiagram-v2
    [*] --> EnLigne
    EnLigne --> Detection: Perte réseau détectée
    Detection --> ModeDégrade: ≤ 5 secondes
    ModeDégrade --> Synchronisation: Réseau rétabli
    Synchronisation --> EnLigne: Sync terminée
    Synchronisation --> ConflitDetecte: Conflit données
    ConflitDetecte --> ResolutionManuelle: Utilisateur résout
    ResolutionManuelle --> EnLigne: Conflit résolu
```

### Cache Local (IndexedDB chiffré AES-256)

| Store | Contenu | Durée de rétention |
|-------|---------|-------------------|
| `patients` | Dossier_Patient consultés | 24 heures glissantes |
| `sync_queue` | Opérations en attente (observations, résultats) | Jusqu'à synchronisation |
| `user_session` | Données de session (hors tokens) | Durée de la session |

### File de synchronisation

Chaque opération hors ligne est stockée avec :
- `id` : identifiant unique de l'opération
- `type` : `CREATE_OBSERVATION` | `CREATE_RESULTAT_ANALYSE`
- `payload` : données de l'opération
- `timestamp` : horodatage de création
- `patient_id` : identifiant du patient concerné
- `user_id` : identifiant de l'utilisateur

La synchronisation s'effectue dans l'ordre chronologique. En cas de conflit (modification concurrente du même Dossier_Patient), le backend conserve les deux versions et signale le conflit pour résolution manuelle.

### Fonctions désactivées en mode dégradé

- Pipeline_Multi_Agents (recommandations cliniques)
- Recherche de patients (serveur)
- Gestion base de connaissances
- Administration

## Infrastructure Docker / LocalStack

### docker-compose.yml (développement)

```yaml
services:
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile.dev
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_GRAPHQL_URL=http://localhost:8000/graphql
      - NEXT_PUBLIC_REST_URL=http://localhost:8000/api/v1
    volumes:
      - ./frontend/src:/app/src
    depends_on:
      - backend

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile.dev
    ports:
      - "8000:8000"
    environment:
      - DATABASE_URL=postgresql://tropcare:tropcare@db:5432/tropcare
      - OPENSEARCH_URL=http://localstack:4566
      - S3_ENDPOINT_URL=http://localstack:4566
      - S3_BUCKET=tropcare-documents
      - JWT_PRIVATE_KEY_FILE=/run/secrets/jwt_private_key
      - JWT_PUBLIC_KEY_FILE=/run/secrets/jwt_public_key
      - LLM_API_KEY=${LLM_API_KEY}
      - LLM_API_URL=${LLM_API_URL}
      - EMBEDDING_MODEL=${EMBEDDING_MODEL:-text-embedding-3-small}
      - ENVIRONMENT=development
      - SEUIL_SIMILARITE=0.75
      - SEUIL_RESISTANCE=0.30
      - SEUIL_ALERTE_EPIDEMIO=10
    volumes:
      - ./backend/app:/app/app
    depends_on:
      db:
        condition: service_healthy
      localstack:
        condition: service_healthy
    secrets:
      - jwt_private_key
      - jwt_public_key

  db:
    image: postgres:16-alpine
    ports:
      - "5432:5432"
    environment:
      - POSTGRES_USER=tropcare
      - POSTGRES_PASSWORD=tropcare
      - POSTGRES_DB=tropcare
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U tropcare"]
      interval: 5s
      timeout: 5s
      retries: 5

  localstack:
    image: localstack/localstack:4.14.0
    ports:
      - "4566:4566"
    environment:
      - SERVICES=opensearch,s3
      - DEFAULT_REGION=eu-west-1
      - OPENSEARCH_ENDPOINT_STRATEGY=path
    volumes:
      - localstack_data:/var/lib/localstack
      - ./scripts/localstack-init.sh:/etc/localstack/init/ready.d/init.sh
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:4566/_localstack/health"]
      interval: 10s
      timeout: 5s
      retries: 10

volumes:
  pgdata:
  localstack_data:

secrets:
  jwt_private_key:
    file: ./secrets/jwt_private.pem
  jwt_public_key:
    file: ./secrets/jwt_public.pem
```

### Structure du projet (extrait)

```
tropcare/
├── docker-compose.yml
├── secrets/
│   ├── jwt_private.pem          # Clé privée RSA pour JWT (non versionnée)
│   └── jwt_public.pem           # Clé publique RSA pour JWT
├── frontend/
│   ├── Dockerfile.dev
│   ├── package.json
│   └── src/
├── backend/
│   ├── Dockerfile.dev
│   ├── pyproject.toml
│   ├── alembic.ini              # Configuration Alembic
│   ├── migrations/              # Scripts de migration Alembic
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 001_initial_schema.py
│   └── app/
│       ├── graphql/
│       ├── api/
│       ├── auth/
│       ├── patients/
│       ├── epidemiology/
│       ├── pipeline/
│       ├── rag/
│       ├── knowledge/
│       ├── ram/
│       ├── notifications/
│       ├── audit/
│       ├── db/
│       │   └── migrations/      # Module app.db.migrations
│       ├── ratelimit/
│       └── config.py
└── scripts/
    └── localstack-init.sh
```

### Migrations de base de données (Alembic)

Les migrations de schéma PostgreSQL sont gérées par [Alembic](https://alembic.sqlalchemy.org/), intégré avec SQLAlchemy. Les scripts de migration sont versionnés dans le dépôt sous `backend/migrations/versions/`.

```bash
# Créer une nouvelle migration
cd backend
alembic revision --autogenerate -m "description de la migration"

# Appliquer les migrations
alembic upgrade head

# Revenir à la version précédente
alembic downgrade -1
```

Le fichier `alembic.ini` à la racine du backend configure la connexion à la base de données via la variable d'environnement `DATABASE_URL`. Le service backend exécute automatiquement `alembic upgrade head` au démarrage pour appliquer les migrations en attente.

### Script d'initialisation LocalStack

```bash
#!/bin/bash
# scripts/localstack-init.sh

# Créer le bucket S3
awslocal s3 mb s3://tropcare-documents

# Créer le domaine OpenSearch
awslocal opensearch create-domain \
  --domain-name tropcare-knowledge \
  --engine-version OpenSearch_2.11

echo "LocalStack initialized: S3 bucket and OpenSearch domain created"
```

## Propriétés de Correction

*Une propriété est une caractéristique ou un comportement qui doit rester vrai pour toutes les exécutions valides d'un système — essentiellement, une déclaration formelle sur ce que le système doit faire. Les propriétés servent de pont entre les spécifications lisibles par l'humain et les garanties de correction vérifiables par la machine.*

### Propriété 1 : Création de patient avec identifiant unique et état initial

*Pour tout* ensemble valide de données démographiques patient (nom, prénom, date_naissance, sexe, motif_consultation renseignés), la création d'un Dossier_Patient SHALL retourner un identifiant unique, enregistrer la date d'admission et initialiser le statut à « en_attente ».

**Valide : Exigences 1.1, 1.6**

### Propriété 2 : Rejet des données patient incomplètes

*Pour tout* ensemble de données patient où au moins un champ obligatoire (nom, prénom, date_naissance, sexe, motif_consultation) est absent ou vide, la création d'un Dossier_Patient SHALL être rejetée et aucun enregistrement ne SHALL être créé.

**Valide : Exigence 1.4**

### Propriété 3 : Détection de doublons par correspondance multi-critères

*Pour toute* paire de données patient, un doublon potentiel SHALL être signalé si et seulement si au moins DEUX des trois critères suivants correspondent : (1) même nom ET prénom (insensible à la casse), (2) même date de naissance, (3) même numéro de téléphone.

**Valide : Exigence 1.5**

### Propriété 4 : Historique des versions après modification

*Pour tout* Dossier_Patient existant et toute modification valide, après la sauvegarde, le nombre de versions dans l'historique SHALL augmenter d'exactement un, et la version précédente SHALL contenir un snapshot des données avant modification.

**Valide : Exigence 1.3**

### Propriété 5 : Recherche patient retourne les correspondances correctes

*Pour tout* ensemble de patients enregistrés et tout terme de recherche (nom, identifiant ou numéro de téléphone), la recherche SHALL retourner tous et uniquement les patients dont au moins un des champs correspond au terme.

**Valide : Exigence 1.2**

### Propriété 6 : Transitions de statut patient avec métadonnées

*Pour tout* Dossier_Patient actif et toute transition de statut valide (sortie guérison, sortie contre avis, transfert, décès), le statut SHALL être mis à jour correctement, les métadonnées associées (date, motif, établissement destination le cas échéant) SHALL être enregistrées, et dans le cas du décès le dossier SHALL être verrouillé en écriture pour les non-administrateurs.

**Valide : Exigences 1.10, 1.11, 1.12**

### Propriété 7 : Ajout de données cliniques au dossier patient

*Pour tout* Dossier_Patient et tout résultat d'analyse (biologie, imagerie, microbiologie) ou observation clinique (examen physique, évolution, note de suivi), l'ajout SHALL associer les données au dossier avec les métadonnées correctes (type, date, utilisateur, horodatage, catégorie).

**Valide : Exigences 1.7, 1.8**

### Propriété 8 : Agrégation épidémiologique correcte

*Pour tout* ensemble de cas classifiés par catégorie épidémiologique et période, le registre agrégé SHALL refléter le nombre exact de cas par catégorie et par période.

**Valide : Exigence 2.2**

### Propriété 9 : Déclenchement d'alerte épidémiologique au seuil

*Pour toute* catégorie épidémiologique et tout nombre de cas par semaine, une alerte SHALL être générée si et seulement si le nombre de cas atteint ou dépasse le Seuil_Alerte_Épidémiologique configuré.

**Valide : Exigence 2.4**

### Propriété 10 : Gestion des catégories épidémiologiques

*Pour toute* séquence d'opérations (ajout, modification, désactivation, réactivation) sur les catégories épidémiologiques, l'état final de chaque catégorie SHALL refléter correctement la dernière opération appliquée.

**Valide : Exigence 2.5**

### Propriété 11 : Orchestration séquentielle du pipeline avec timeouts

*Pour toute* soumission de consultation avec des agents mockés, le pipeline SHALL exécuter les agents dans l'ordre strict Triage → Diagnostic → Thérapeutique, et si un agent dépasse 10 secondes ou le pipeline dépasse 30 secondes, une erreur de timeout SHALL être levée.

**Valide : Exigences 3.1, 3.6**

### Propriété 12 : Filtrage des diagnostics par Score_Confiance

*Pour toute* liste de diagnostics différentiels avec des scores de confiance dans [0.0, 1.0], seuls les diagnostics ayant un Score_Confiance ≥ 0.3 SHALL être retenus, et tous les diagnostics avec un score < 0.3 SHALL être exclus.

**Valide : Exigence 3.3**

### Propriété 13 : Disposition des recommandations cliniques (validation/rejet)

*Pour toute* Recommandation_Clinique, si elle est validée, elle SHALL être associée au Dossier_Patient avec l'identifiant du validateur et l'horodatage ; si elle est rejetée, elle ne SHALL PAS être associée au Dossier_Patient et le rejet SHALL être journalisé avec l'identifiant, l'horodatage et le motif.

**Valide : Exigences 3.9, 3.10**

### Propriété 14 : Filtrage RAG par seuil de similarité

*Pour tout* ensemble de résultats de recherche k-NN avec des scores de similarité cosinus, seuls les fragments ayant un score ≥ Seuil_Similarité (configurable, défaut 0.75) SHALL être retournés, et chaque fragment SHALL inclure ses métadonnées (source, date_publication, catégorie) et son score.

**Valide : Exigences 4.2, 4.3**

### Propriété 15 : Validation format et taille des documents

*Pour tout* fichier soumis à la Base_Connaissances, le système SHALL accepter uniquement les formats PDF, DOCX, TXT et Excel avec une taille ≤ 50 Mo, et SHALL rejeter tout autre format ou toute taille supérieure.

**Valide : Exigences 4.6, 4.7**

### Propriété 16 : Signalement de résistance antimicrobienne

*Pour tout* couple (pathogène, antibiotique) proposé par l'Agent_Thérapeutique, si le taux de résistance dans les Données_RAM dépasse le Seuil_Résistance (configurable, défaut 30%), le système SHALL signaler le risque et proposer une alternative avec un taux inférieur.

**Valide : Exigence 5.2**

### Propriété 17 : Contrôle d'accès basé sur les rôles

*Pour tout* utilisateur et toute opération protégée (gestion Base_Connaissances, gestion utilisateurs, import Données_RAM, configuration seuils), l'opération SHALL réussir si et seulement si l'utilisateur possède le rôle administrateur ; les rôles médecin et infirmier SHALL être rejetés.

**Valide : Exigences 4.5, 5.5, 8.4**

### Propriété 18 : Aller-retour sérialisation JSON

*Pour tout* objet JSON valide sérialisé par le Backend, la désérialisation puis la re-sérialisation SHALL produire un objet équivalent à l'original.

**Valide : Exigence 7.12**

### Propriété 19 : Rejet des requêtes non authentifiées

*Pour toute* requête GraphQL ou REST sans jeton JWT valide, le Backend SHALL retourner un code HTTP 401.

**Valide : Exigence 7.4**

### Propriété 20 : Limitation de profondeur et complexité GraphQL

*Pour toute* requête GraphQL dont la profondeur d'imbrication dépasse 10 niveaux ou dont la complexité dépasse le seuil configuré, le Backend SHALL rejeter la requête avec un message d'erreur explicite.

**Valide : Exigences 7.5, 7.6**

### Propriété 21 : Format d'erreur GraphQL conforme à la spécification

*Pour toute* requête GraphQL invalide (erreur de validation), la réponse SHALL contenir un tableau `errors` avec un message descriptif et la localisation du champ invalide, conformément à la spécification GraphQL.

**Valide : Exigence 7.9**

### Propriété 22 : Message d'erreur générique sur identifiants invalides

*Pour toute* tentative de connexion avec des identifiants invalides (mauvais utilisateur, mauvais mot de passe, ou les deux), le Backend SHALL retourner le même message d'erreur générique sans révéler lequel est incorrect.

**Valide : Exigence 8.2**

### Propriété 23 : Rotation systématique des refresh tokens

*Pour toute* opération de rafraîchissement avec un refresh token valide, le Backend SHALL générer un nouveau access token et un nouveau refresh token, et l'ancien refresh token SHALL être invalidé.

**Valide : Exigence 8.9**

### Propriété 24 : Invalidation de toutes les sessions sur refresh token invalide

*Pour tout* refresh token expiré ou invalide soumis au endpoint de rafraîchissement, le Backend SHALL retourner un code 401 et invalider toutes les sessions actives de l'utilisateur concerné.

**Valide : Exigence 8.10**

### Propriété 25 : Stockage haché des refresh tokens

*Pour tout* refresh token généré, la valeur stockée en base de données SHALL être un hash SHA-256 du token original et ne SHALL jamais être égale au token en clair.

**Valide : Exigence 8.11**

### Propriété 26 : Limite de sessions simultanées avec éviction

*Pour tout* utilisateur, le nombre de sessions actives ne SHALL jamais dépasser 3. Si une 4ème session est créée, la session la plus ancienne SHALL être invalidée.

**Valide : Exigences 8.16, 8.17**

### Propriété 27 : Invalidation des sessions sur réinitialisation de mot de passe

*Pour tout* utilisateur dont le mot de passe est réinitialisé ou dont le compte est verrouillé, toutes les sessions actives SHALL être invalidées.

**Valide : Exigence 8.19**

### Propriété 28 : Vérification de la liste de révocation

*Pour tout* access token ajouté à la liste de révocation, toute requête API utilisant ce token SHALL être rejetée.

**Valide : Exigence 8.20**

### Propriété 29 : Protection du dernier compte administrateur

*Pour toute* tentative de suppression du dernier compte utilisateur possédant le rôle administrateur, le Backend SHALL rejeter la suppression.

**Valide : Exigence 8.15**

### Propriété 30 : Complétude de la journalisation d'audit

*Pour toute* action d'écriture sur un Dossier_Patient, toute exécution du pipeline, et tout accès en lecture à un Dossier_Patient, le Backend SHALL créer une entrée de journal d'audit contenant l'identifiant de l'utilisateur, l'horodatage et les détails de l'action.

**Valide : Exigences 9.1, 9.2, 11.7**

### Propriété 31 : Filtrage des journaux d'audit

*Pour tout* ensemble de journaux d'audit et tout filtre (utilisateur, patient, type d'action, période), les résultats retournés SHALL correspondre exactement aux critères du filtre.

**Valide : Exigence 9.4**

### Propriété 32 : Anonymisation des données patient avant envoi au LLM

*Pour tout* Dossier_Patient, les données transmises au Pipeline_Multi_Agents ne SHALL contenir aucun identifiant direct (nom, prénom, numéro de téléphone, adresse), et les données cliniques (symptômes, signes vitaux, résultats d'analyses) SHALL être préservées intégralement.

**Valide : Exigence 11.4**

### Propriété 33 : Validation de la politique de mot de passe

*Pour toute* chaîne de caractères soumise comme mot de passe, la validation SHALL accepter uniquement les chaînes d'au moins 12 caractères contenant au moins une majuscule, une minuscule, un chiffre et un caractère spécial.

**Valide : Exigence 11.5**

### Propriété 34 : Verrouillage de compte après tentatives échouées

*Pour tout* compte utilisateur, après exactement 5 tentatives de connexion échouées consécutives, le compte SHALL être verrouillé et toute tentative ultérieure SHALL être rejetée jusqu'à réinitialisation par un administrateur.

**Valide : Exigence 11.6**

### Propriété 35 : Cache local avec rétention 24 heures

*Pour tout* Dossier_Patient consulté, le Cache_Local SHALL le conserver pendant 24 heures et l'évincer au-delà de cette durée.

**Valide : Exigence 10.1**

### Propriété 36 : Synchronisation dans l'ordre chronologique

*Pour toute* séquence d'opérations stockées dans la File_Synchronisation, la synchronisation avec le Backend SHALL s'effectuer dans l'ordre chronologique de création des opérations.

**Valide : Exigence 10.4**

### Propriété 37 : Détection et préservation des conflits de synchronisation

*Pour toute* modification concurrente du même Dossier_Patient (une locale hors ligne, une sur le serveur), le Backend SHALL conserver les deux versions et signaler le conflit à l'utilisateur.

**Valide : Exigence 10.5**

### Propriété 38 : Retry avec backoff exponentiel

*Pour toute* défaillance d'un composant critique, le Backend SHALL effectuer jusqu'à 3 tentatives avec un délai exponentiel croissant entre chaque tentative, et signaler l'indisponibilité uniquement après l'échec de la 3ème tentative.

**Valide : Exigence 12.5**

### Propriété 39 : Rejet des transitions de statut patient invalides

*Pour toute* paire (statut_actuel, statut_cible) d'un Dossier_Patient, la transition SHALL être acceptée si et seulement si elle figure dans la machine à états valide (en_attente_consultation → en_cours_traitement ; en_cours_traitement → sorti_guerison | sorti_contre_avis | transfere | decede). Toute autre transition SHALL être rejetée avec une erreur INVALID_STATUS_TRANSITION.

**Valide : Exigence 1.13**

### Propriété 40 : Limitation de débit avec réponse HTTP 429

*Pour tout* endpoint soumis à une limite de débit L (10/IP/min pour login, 20/user/min pour le pipeline, 100/user/min pour l'API générale), la N-ième requête dans la fenêtre temporelle SHALL réussir si N ≤ L, et SHALL être rejetée avec un code HTTP 429 et un en-tête Retry-After contenant un entier positif si N > L.

**Valide : Exigences 8.21, 8.22, 8.23, 8.24**

### Propriété 41 : Persistance des notifications jusqu'à acquittement

*Pour toute* notification créée (alerte épidémiologique ou autre), la notification SHALL apparaître dans la liste des notifications non acquittées de l'utilisateur destinataire jusqu'à ce qu'elle soit explicitement acquittée. Après acquittement, elle ne SHALL plus apparaître dans les notifications non acquittées.

**Valide : Exigence 2.5**


## Gestion des Erreurs

### Stratégie globale

| Couche | Stratégie | Détail |
|--------|-----------|--------|
| Frontend | Affichage utilisateur + retry | Messages d'erreur en français, retry automatique pour les erreurs réseau |
| API GraphQL | Erreurs conformes à la spec GraphQL | Tableau `errors` avec message, localisation, extensions (code, correlation_id) |
| API REST | Codes HTTP standards + JSON | 400 (validation), 401 (auth), 403 (autorisation), 404 (non trouvé), 500 (interne) |
| Pipeline | Timeout + fallback | 10s/agent, 30s global, journalisation des incidents |
| RAG | Dégradation gracieuse | Si OpenSearch indisponible, pipeline continue sans enrichissement RAG |
| Base de données | Retry + circuit breaker | 3 tentatives avec backoff exponentiel |
| Services externes (LLM) | Retry + circuit breaker | 3 tentatives, TLS 1.2, journalisation des erreurs |

### Codes d'erreur applicatifs

```python
class ErrorCode(str, Enum):
    # Authentification
    INVALID_CREDENTIALS = "AUTH_001"
    TOKEN_EXPIRED = "AUTH_002"
    INSUFFICIENT_PERMISSIONS = "AUTH_003"
    ACCOUNT_LOCKED = "AUTH_004"
    PASSWORD_CHANGE_REQUIRED = "AUTH_005"
    SESSION_LIMIT_EXCEEDED = "AUTH_006"
    
    # Patient
    PATIENT_NOT_FOUND = "PAT_001"
    DUPLICATE_PATIENT = "PAT_002"
    PATIENT_LOCKED = "PAT_003"
    INVALID_STATUS_TRANSITION = "PAT_004"
    MISSING_REQUIRED_FIELDS = "PAT_005"
    
    # Pipeline
    PIPELINE_TIMEOUT = "PIPE_001"
    AGENT_TIMEOUT = "PIPE_002"
    LLM_UNAVAILABLE = "PIPE_003"
    
    # RAG
    OPENSEARCH_UNAVAILABLE = "RAG_001"
    INDEXATION_FAILED = "RAG_002"
    
    # Documents
    INVALID_FILE_FORMAT = "DOC_001"
    FILE_TOO_LARGE = "DOC_002"
    S3_UPLOAD_FAILED = "DOC_003"
    
    # Synchronisation
    SYNC_CONFLICT = "SYNC_001"
    
    # Général
    INTERNAL_ERROR = "GEN_001"
    QUERY_TOO_DEEP = "GEN_002"
    QUERY_TOO_COMPLEX = "GEN_003"
    LAST_ADMIN_DELETION = "GEN_004"
    RATE_LIMIT_EXCEEDED = "GEN_005"
```

### Format d'erreur GraphQL

```json
{
  "errors": [
    {
      "message": "Les champs obligatoires suivants sont manquants : nom, date_naissance",
      "locations": [{ "line": 2, "column": 3 }],
      "path": ["creerPatient"],
      "extensions": {
        "code": "PAT_005",
        "correlation_id": "550e8400-e29b-41d4-a716-446655440000"
      }
    }
  ]
}
```

### Format d'erreur REST

```json
{
  "error": {
    "code": "DOC_002",
    "message": "La taille du fichier dépasse la limite maximale de 50 Mo",
    "correlation_id": "550e8400-e29b-41d4-a716-446655440000"
  }
}
```

### Gestion des timeouts du pipeline

```mermaid
graph TD
    START[Début Pipeline] --> T1{Agent Triage<br/>≤ 10s}
    T1 -->|Succès| T2{Agent Diagnostic<br/>≤ 10s}
    T1 -->|Timeout| ERR1[Log PIPE_002<br/>Erreur PIPE_001]
    T2 -->|Succès| T3{Agent Thérapeutique<br/>≤ 10s}
    T2 -->|Timeout| ERR2[Log PIPE_002<br/>Erreur PIPE_001]
    T3 -->|Succès| OK[Recommandation_Clinique]
    T3 -->|Timeout| ERR3[Log PIPE_002<br/>Erreur PIPE_001]
    
    START --> GLOBAL{Timeout global<br/>30s}
    GLOBAL -->|Dépassé| ERR4[Log + Erreur PIPE_001]
```

## Stratégie de Tests

### Approche duale

L'application utilise une approche de test duale combinant tests unitaires (exemples spécifiques) et tests basés sur les propriétés (vérification universelle) :

| Type de test | Objectif | Outils |
|-------------|----------|--------|
| Tests unitaires (exemples) | Cas spécifiques, edge cases, intégration | pytest, Jest/Vitest |
| Tests basés sur les propriétés | Propriétés universelles, couverture exhaustive | Hypothesis (Python), fast-check (TypeScript) |
| Tests d'intégration | Interactions entre composants, services externes | pytest + Docker, Playwright |
| Tests de fumée (smoke) | Configuration, démarrage, infrastructure | pytest, Docker Compose |
| Tests d'accessibilité | WCAG 2.1 AA | axe-core, Lighthouse |

### Configuration des tests basés sur les propriétés

- **Bibliothèque backend** : [Hypothesis](https://hypothesis.readthedocs.io/) pour Python
- **Bibliothèque frontend** : [fast-check](https://fast-check.dev/) pour TypeScript
- **Minimum 100 itérations** par test de propriété
- **Tag** : chaque test référence la propriété du document de conception
- **Format du tag** : `Feature: tropcare, Property {numéro}: {texte_propriété}`

### Répartition des tests par exigence

| Exigence | Tests de propriété | Tests unitaires | Tests d'intégration | Tests de fumée |
|----------|-------------------|-----------------|---------------------|----------------|
| 1. Patients | P1-P7, P39 | Vue consolidée, edge cases | — | — |
| 2. Épidémiologie | P8-P10, P41 | Dashboard, notifications | — | — |
| 3. Pipeline | P11-P13 | Avertissement IA, boutons UI | Souscription WebSocket | — |
| 4. RAG | P14-P15 | — | Indexation, recherche | — |
| 5. Calibration RAM | P16 | — | Interrogation DB | — |
| 6. Frontend UI | — | Formulaires, responsive, tactile | — | Langue française |
| 7. API | P18-P21 | Introspection, Swagger, corrélation | Souscription | Schéma, endpoints, versionnement |
| 8. Auth | P22-P29, P40 | Durées de vie, première connexion | — | Rôles |
| 9. Audit | P30-P31 | — | — | Rétention 5 ans |
| 10. Mode dégradé | P35-P37 | Bascule ≤5s, désactivation pipeline | — | — |
| 11. Protection données | P32-P34 | Chiffrement cache | — | AES-256, TLS |
| 12. Performance | P38 | — | RAG <3s, pages <4s, 50 users | Disponibilité, sauvegardes |
| 13. Structure projet | — | — | — | Docker Compose, LocalStack |

### Exemples de tests de propriété (Hypothesis)

```python
# Propriété 3 : Détection de doublons
from hypothesis import given, strategies as st, settings

@settings(max_examples=100)
@given(
    nom=st.text(min_size=1, max_size=50),
    prenom=st.text(min_size=1, max_size=50),
    date_naissance=st.dates(),
    telephone=st.from_regex(r"\+228\d{8}", fullmatch=True),
)
def test_duplicate_detection_requires_two_matching_criteria(
    nom, prenom, date_naissance, telephone
):
    """Feature: tropcare, Property 3: Détection de doublons par correspondance multi-critères"""
    # ... test implementation
    pass

# Propriété 12 : Filtrage Score_Confiance
@settings(max_examples=100)
@given(
    diagnostics=st.lists(
        st.tuples(st.text(min_size=1), st.floats(min_value=0.0, max_value=1.0)),
        min_size=0, max_size=20
    )
)
def test_confidence_score_filtering(diagnostics):
    """Feature: tropcare, Property 12: Filtrage des diagnostics par Score_Confiance"""
    filtered = filter_diagnostics(diagnostics, threshold=0.3)
    for name, score in filtered:
        assert score >= 0.3
    for name, score in diagnostics:
        if score >= 0.3:
            assert (name, score) in filtered
```

### Exemples de tests de propriété (fast-check)

```typescript
// Propriété 18 : Aller-retour sérialisation JSON
import fc from "fast-check";

test("Feature: tropcare, Property 18: Aller-retour sérialisation JSON", () => {
  fc.assert(
    fc.property(fc.jsonValue(), (value) => {
      const serialized = JSON.stringify(value);
      const deserialized = JSON.parse(serialized);
      const reserialized = JSON.stringify(deserialized);
      expect(reserialized).toEqual(serialized);
    }),
    { numRuns: 100 }
  );
});
```
