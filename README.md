# TropCare

Application hospitalière destinée aux établissements de santé du Togo. TropCare permet la gestion des patients souffrant de cas épidémiologiques variés et intègre un pipeline multi-agents LLM couplé à la Génération Augmentée par Récupération (RAG) pour fournir des recommandations diagnostiques et thérapeutiques fondées sur les preuves.

> **Avertissement** : Les recommandations générées par TropCare constituent une aide à la décision clinique et ne se substituent en aucun cas au jugement du professionnel de santé.

## Fonctionnalités principales

- **Gestion des patients** — Enregistrement, suivi du parcours de soins (admission → traitement → sortie/transfert), résultats d'analyses, observations cliniques
- **Classification épidémiologique** — Catégorisation des cas (paludisme, fièvre typhoïde, choléra, méningite, etc.) avec tableau de bord et alertes configurables
- **Pipeline multi-agents LLM** — Triage, diagnostic différentiel et recommandations thérapeutiques orchestrés séquentiellement
- **RAG médical** — Recommandations enrichies par les directives OMS, le formulaire CAME et les données locales de résistance antimicrobienne (RAM) du Togo
- **Mode dégradé** — Fonctionnement hors ligne avec cache local et synchronisation différée, adapté aux conditions réseau du Togo
- **Sécurité** — Authentification JWT, chiffrement AES-256, anonymisation des données avant envoi au LLM, conformité loi togolaise n°2019-014

## Stack technique

| Couche | Technologie |
|--------|-------------|
| Frontend | Next.js (React) |
| Backend | Python (API REST) |
| Pipeline LLM | Multi-agents (Triage, Diagnostic, Thérapeutique) |
| RAG | Moteur d'indexation vectorielle |
| Base de données | Structurée (patients, RAM tabulaire) + vectorielle (documents) |

## Structure du projet

```
tropcare/
├── frontend/                # Application Next.js
│   ├── src/
│   │   ├── app/             # Pages et routes Next.js
│   │   ├── components/      # Composants d'interface
│   │   ├── services/        # Services API (appels backend)
│   │   ├── types/           # Types TypeScript
│   │   └── utils/           # Utilitaires
│   └── package.json
├── backend/                 # Application Python
│   ├── app/
│   │   ├── api/             # Routes API REST (/api/v1/)
│   │   ├── services/        # Services métier
│   │   ├── agents/          # Agents LLM (triage, diagnostic, thérapeutique)
│   │   ├── rag/             # Moteur RAG et indexation
│   │   ├── models/          # Modèles de données
│   │   └── config/          # Configuration (seuils, connexions)
│   └── pyproject.toml
└── README.md
```

## Rôles utilisateur

| Rôle | Patients | Recommandations LLM | Base de connaissances | Administration |
|------|----------|---------------------|-----------------------|----------------|
| Médecin | Accès complet (y compris décès) | Valider / Rejeter | Lecture seule | — |
| Infirmier | Créer, consulter, modifier | Valider / Rejeter | Lecture seule | — |
| Administrateur | Accès complet | Valider / Rejeter | Gestion complète | Utilisateurs, seuils, audit |

## Démarrage rapide

### Prérequis

- Node.js 18+
- Python 3.11+
- Base de données PostgreSQL (ou équivalent)
- Clé API pour le service LLM

### Installation

```bash
# Frontend
cd frontend
npm install
npm run dev

# Backend
cd backend
pip install -e .
uvicorn app.main:app --reload
```

### Configuration

Copier le fichier d'environnement et renseigner les variables :

```bash
cp backend/.env.example backend/.env
```

Variables requises :
- `DATABASE_URL` — Connexion à la base de données
- `LLM_API_KEY` — Clé API du service LLM
- `JWT_SECRET` — Secret pour la signature des jetons JWT
- `SEUIL_SIMILARITE` — Score minimal RAG (défaut : 0.75)
- `SEUIL_RESISTANCE` — Taux de résistance RAM (défaut : 0.30)
- `SEUIL_ALERTE_EPIDEMIO` — Cas/semaine pour alerte (défaut : 10)

## Licence

Voir [LICENSE](LICENSE).
