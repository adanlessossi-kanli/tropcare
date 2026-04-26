"""Python enums matching the database string values."""

import enum


class Role(str, enum.Enum):
    medecin = "medecin"
    infirmier = "infirmier"
    administrateur = "administrateur"


class StatutPriseEnCharge(str, enum.Enum):
    en_attente = "en_attente"
    en_cours_traitement = "en_cours_traitement"
    sorti_guerison = "sorti_guerison"
    sorti_contre_avis = "sorti_contre_avis"
    transfere = "transfere"
    decede = "decede"


class TypeAnalyse(str, enum.Enum):
    biologie = "biologie"
    imagerie = "imagerie"
    microbiologie = "microbiologie"


class StatutAnalyse(str, enum.Enum):
    en_attente = "en_attente"
    valide = "valide"


class CategorieObservation(str, enum.Enum):
    examen_physique = "examen_physique"
    evolution = "evolution"
    note_suivi = "note_suivi"


class NiveauGravite(str, enum.Enum):
    urgence_critique = "urgence_critique"
    urgence_moderee = "urgence_moderee"
    consultation_standard = "consultation_standard"


class StatutRecommandation(str, enum.Enum):
    en_attente = "en_attente"
    validee = "validee"
    rejetee = "rejetee"


class EtapePipeline(str, enum.Enum):
    triage = "triage"
    diagnostic = "diagnostic"
    therapeutique = "therapeutique"
    termine = "termine"
    erreur = "erreur"


class TypeAction(str, enum.Enum):
    lecture = "lecture"
    creation = "creation"
    modification = "modification"
    suppression = "suppression"
    pipeline = "pipeline"
    connexion = "connexion"
    deconnexion = "deconnexion"
