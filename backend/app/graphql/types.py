"""Strawberry code-first GraphQL types for TropCare.

These Python types are the source of truth for the GraphQL schema (Req 7.1).
"""

import enum
from datetime import date, datetime
from typing import Optional

import strawberry
from strawberry.scalars import JSON

# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


@strawberry.enum
class Role(enum.Enum):
    MEDECIN = "medecin"
    INFIRMIER = "infirmier"
    ADMINISTRATEUR = "administrateur"


@strawberry.enum
class StatutPriseEnCharge(enum.Enum):
    EN_ATTENTE = "en_attente"
    EN_TRAITEMENT = "en_cours_traitement"
    SORTI_GUERISON = "sorti_guerison"
    SORTI_CONTRE_AVIS = "sorti_contre_avis"
    TRANSFERE = "transfere"
    DECEDE = "decede"


@strawberry.enum
class TypeAnalyse(enum.Enum):
    BIOLOGIE = "biologie"
    IMAGERIE = "imagerie"
    MICROBIOLOGIE = "microbiologie"


@strawberry.enum
class StatutAnalyse(enum.Enum):
    EN_ATTENTE = "en_attente"
    VALIDE = "valide"


@strawberry.enum
class CategorieObservation(enum.Enum):
    EXAMEN_PHYSIQUE = "examen_physique"
    EVOLUTION = "evolution"
    NOTE_SUIVI = "note_suivi"


@strawberry.enum
class NiveauGravite(enum.Enum):
    URGENCE_CRITIQUE = "urgence_critique"
    URGENCE_MODEREE = "urgence_moderee"
    CONSULTATION_STANDARD = "consultation_standard"


@strawberry.enum
class StatutRecommandation(enum.Enum):
    EN_ATTENTE = "en_attente"
    VALIDEE = "validee"
    REJETEE = "rejetee"


@strawberry.enum
class EtapePipeline(enum.Enum):
    TRIAGE = "triage"
    DIAGNOSTIC = "diagnostic"
    THERAPEUTIQUE = "therapeutique"
    TERMINE = "termine"
    ERREUR = "erreur"


# ---------------------------------------------------------------------------
# Object types
# ---------------------------------------------------------------------------


@strawberry.type
class UtilisateurType:
    id: strawberry.ID
    nom: str
    prenom: str
    email: str
    role: Role
    actif: bool


@strawberry.type
class ResultatAnalyseType:
    id: strawberry.ID
    type_analyse: TypeAnalyse
    description: str
    resultats: JSON
    statut: StatutAnalyse
    date_realisation: Optional[date]
    enregistre_par: Optional[UtilisateurType]
    cree_le: datetime


@strawberry.type
class ObservationCliniqueType:
    id: strawberry.ID
    categorie: CategorieObservation
    contenu: str
    utilisateur: Optional[UtilisateurType]
    horodatage: datetime


@strawberry.type
class SourceDocumentaireType:
    document_id: strawberry.ID
    nom_document: str
    categorie: str
    date_publication: Optional[date]
    score_similarite: float
    extrait: str


@strawberry.type
class AlerteResistanceType:
    antibiotique: str
    pathogene: str
    taux_resistance: float
    seuil_resistance: float
    alternative_suggeree: str


@strawberry.type
class MedicamentType:
    nom: str
    disponible_came: bool
    alternative: Optional[str] = None


@strawberry.type
class ResultatTriageType:
    niveau_gravite: NiveauGravite
    justification: str
    sources_documentaires: list[SourceDocumentaireType]


@strawberry.type
class DiagnosticDifferentielType:
    nom: str
    score_confiance: float
    justification: str
    sources_documentaires: list[SourceDocumentaireType]


@strawberry.type
class PlanTraitementType:
    diagnostic: str
    medicaments: list[MedicamentType]
    posologie: str
    duree: str
    alertes_resistance: list[AlerteResistanceType]
    sources_documentaires: list[SourceDocumentaireType]


@strawberry.type
class RecommandationCliniqueType:
    id: strawberry.ID
    consultation_id: strawberry.ID
    resultat_triage: Optional[ResultatTriageType]
    diagnostics_differentiels: list[DiagnosticDifferentielType]
    plan_traitement: list[PlanTraitementType]
    sources_documentaires: list[SourceDocumentaireType]
    date_ram: Optional[datetime]
    statut: StatutRecommandation
    validee_par: Optional[UtilisateurType]
    date_validation: Optional[datetime]
    motif_rejet: Optional[str]
    cree_le: datetime


@strawberry.type
class CategorieEpidemioType:
    id: strawberry.ID
    nom: str
    active: bool


@strawberry.type
class ClassificationEpidemioType:
    id: strawberry.ID
    categorie: CategorieEpidemioType
    cree_le: datetime


@strawberry.type
class PatientType:
    id: strawberry.ID
    nom: str
    prenom: str
    date_naissance: date
    sexe: str
    telephone: Optional[str]
    adresse: Optional[str]
    motif_consultation: str
    date_admission: datetime
    statut_prise_en_charge: StatutPriseEnCharge
    resultats_analyses: list[ResultatAnalyseType]
    observations_cliniques: list[ObservationCliniqueType]
    recommandations: list[RecommandationCliniqueType]
    classifications_epidemio: list[ClassificationEpidemioType]
    version: int
    cree_le: datetime
    modifie_le: datetime


# ---------------------------------------------------------------------------
# Pagination (Relay-style)
# ---------------------------------------------------------------------------


@strawberry.type
class PageInfo:
    has_next_page: bool
    has_previous_page: bool
    start_cursor: Optional[str] = None
    end_cursor: Optional[str] = None


@strawberry.type
class PatientEdge:
    node: PatientType
    cursor: str


@strawberry.type
class PatientConnection:
    edges: list[PatientEdge]
    page_info: PageInfo
    total_count: int


@strawberry.type
class JournalAuditType:
    id: strawberry.ID
    utilisateur: Optional[UtilisateurType]
    type_action: str
    entite_type: Optional[str]
    entite_id: Optional[strawberry.ID]
    details: Optional[JSON]
    correlation_id: Optional[str]
    horodatage: datetime


@strawberry.type
class JournalAuditEdge:
    node: JournalAuditType
    cursor: str


@strawberry.type
class JournalAuditConnection:
    edges: list[JournalAuditEdge]
    page_info: PageInfo
    total_count: int


@strawberry.type
class DocumentConnaissancesType:
    id: strawberry.ID
    nom_fichier: str
    format: str
    taille_octets: int
    categorie: Optional[str]
    date_publication: Optional[date]
    charge_par: Optional[UtilisateurType]
    cree_le: datetime


@strawberry.type
class DocumentConnaissancesEdge:
    node: DocumentConnaissancesType
    cursor: str


@strawberry.type
class DocumentConnaissancesConnection:
    edges: list[DocumentConnaissancesEdge]
    page_info: PageInfo
    total_count: int


@strawberry.type
class NotificationType:
    id: strawberry.ID
    type: str
    titre: str
    message: str
    lue: bool
    acquittee: bool
    entite_type: Optional[str]
    entite_id: Optional[strawberry.ID]
    cree_le: datetime
    acquittee_le: Optional[datetime]


@strawberry.type
class ConsultationLanceeType:
    consultation_id: strawberry.ID
    message: str


@strawberry.type
class StatistiqueEpidemioType:
    categorie: CategorieEpidemioType
    nombre_cas: int
    periode: str


@strawberry.type
class AlerteEpidemioType:
    id: strawberry.ID
    categorie: CategorieEpidemioType
    nombre_cas: int
    periode: str
    declenchee_le: datetime


@strawberry.type
class DonneesRAMType:
    id: strawberry.ID
    pathogene: str
    antibiotique: str
    taux_resistance: float
    date_mise_a_jour: Optional[date]


@strawberry.type
class SeuilConfigurationType:
    cle: str
    valeur: float
    valeur_min: float
    valeur_max: float


@strawberry.type
class ConflitSynchronisationType:
    patient_id: strawberry.ID
    version_locale: JSON
    version_serveur: JSON
    horodatage: datetime


@strawberry.type
class ProgressionPipelineType:
    consultation_id: strawberry.ID
    etape: EtapePipeline
    message: Optional[str]
    timestamp: datetime


# ---------------------------------------------------------------------------
# Input types
# ---------------------------------------------------------------------------


@strawberry.input
class CreerPatientInput:
    nom: str
    prenom: str
    date_naissance: date
    sexe: str
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    motif_consultation: str = ""


@strawberry.input
class ModifierPatientInput:
    nom: Optional[str] = None
    prenom: Optional[str] = None
    telephone: Optional[str] = None
    adresse: Optional[str] = None
    motif_consultation: Optional[str] = None


@strawberry.input
class AjouterResultatAnalyseInput:
    patient_id: strawberry.ID
    type_analyse: TypeAnalyse
    description: str
    resultats: JSON
    date_realisation: date


@strawberry.input
class AjouterObservationInput:
    patient_id: strawberry.ID
    categorie: CategorieObservation
    contenu: str


@strawberry.input
class SoumettreConsultationInput:
    patient_id: strawberry.ID
    symptomes: list[str]
    signes_vitaux: JSON
    antecedents: Optional[list[str]] = None


@strawberry.input
class EnregistrerSortieInput:
    patient_id: strawberry.ID
    statut: StatutPriseEnCharge
    motif: str
    etablissement_destination: Optional[str] = None


@strawberry.input
class EnregistrerDecesInput:
    patient_id: strawberry.ID
    date_heure_deces: datetime


@strawberry.input
class CreerUtilisateurInput:
    nom: str
    prenom: str
    email: str
    mot_de_passe: str
    role: Role


@strawberry.input
class ImporterRAMInput:
    pathogene: str
    antibiotique: str
    taux_resistance: float


@strawberry.input
class FiltreAuditInput:
    utilisateur_id: Optional[strawberry.ID] = None
    patient_id: Optional[strawberry.ID] = None
    type_action: Optional[str] = None
    date_debut: Optional[datetime] = None
    date_fin: Optional[datetime] = None
