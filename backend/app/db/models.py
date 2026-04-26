"""SQLAlchemy 2.0 ORM models for TropCare."""

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.sql import text


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------------------
# Utilisateur
# ---------------------------------------------------------------------------
class Utilisateur(Base):
    __tablename__ = "utilisateur"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    nom: Mapped[str] = mapped_column(String, nullable=False)
    prenom: Mapped[str] = mapped_column(String, nullable=False)
    email: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    mot_de_passe_hash: Mapped[str] = mapped_column(String, nullable=False)
    role: Mapped[str] = mapped_column(String, nullable=False)
    actif: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    tentatives_echouees: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    verrouille: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    changement_mdp_requis: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    sessions: Mapped[list["Session"]] = relationship(
        "Session", back_populates="utilisateur", lazy="selectin"
    )
    journal_audits: Mapped[list["JournalAudit"]] = relationship(
        "JournalAudit", back_populates="utilisateur", lazy="selectin"
    )
    notifications: Mapped[list["Notification"]] = relationship(
        "Notification", back_populates="utilisateur", lazy="selectin"
    )


# ---------------------------------------------------------------------------
# Session
# ---------------------------------------------------------------------------
class Session(Base):
    __tablename__ = "session"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    utilisateur_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=False
    )
    refresh_token_hash: Mapped[str] = mapped_column(String, nullable=False)
    appareil_info: Mapped[str | None] = mapped_column(String, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    expire_le: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoquee: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    # Relationships
    utilisateur: Mapped["Utilisateur"] = relationship(
        "Utilisateur", back_populates="sessions"
    )


# ---------------------------------------------------------------------------
# RevocationToken
# ---------------------------------------------------------------------------
class RevocationToken(Base):
    __tablename__ = "revocation_token"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    jeton_acces_jti: Mapped[str] = mapped_column(String, nullable=False, index=True)
    expire_le: Mapped[datetime] = mapped_column(DateTime, nullable=False)


# ---------------------------------------------------------------------------
# Patient
# ---------------------------------------------------------------------------
class Patient(Base):
    __tablename__ = "patient"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    nom: Mapped[str] = mapped_column(String, nullable=False)
    prenom: Mapped[str] = mapped_column(String, nullable=False)
    date_naissance: Mapped[date] = mapped_column(Date, nullable=False)
    sexe: Mapped[str] = mapped_column(String, nullable=False)
    telephone: Mapped[str | None] = mapped_column(String, nullable=True)
    adresse: Mapped[str | None] = mapped_column(String, nullable=True)
    motif_consultation: Mapped[str] = mapped_column(String, nullable=False)
    date_admission: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    statut_prise_en_charge: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'en_attente'")
    )
    etablissement_destination: Mapped[str | None] = mapped_column(
        String, nullable=True
    )
    motif_sortie: Mapped[str | None] = mapped_column(String, nullable=True)
    date_sortie: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    date_deces: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verrouille_ecriture: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    version: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    cree_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )

    # Relationships
    versions: Mapped[list["PatientVersion"]] = relationship(
        "PatientVersion", back_populates="patient", lazy="selectin"
    )
    resultats_analyses: Mapped[list["ResultatAnalyse"]] = relationship(
        "ResultatAnalyse", back_populates="patient", lazy="selectin"
    )
    observations_cliniques: Mapped[list["ObservationClinique"]] = relationship(
        "ObservationClinique", back_populates="patient", lazy="selectin"
    )
    recommandations: Mapped[list["RecommandationClinique"]] = relationship(
        "RecommandationClinique", back_populates="patient", lazy="selectin"
    )
    classifications_epidemio: Mapped[list["ClassificationEpidemio"]] = relationship(
        "ClassificationEpidemio", back_populates="patient", lazy="selectin"
    )


# ---------------------------------------------------------------------------
# PatientVersion
# ---------------------------------------------------------------------------
class PatientVersion(Base):
    __tablename__ = "patient_version"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id"), nullable=False
    )
    numero_version: Mapped[int] = mapped_column(Integer, nullable=False)
    donnees_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    modifie_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    patient: Mapped["Patient"] = relationship(
        "Patient", back_populates="versions"
    )


# ---------------------------------------------------------------------------
# ResultatAnalyse
# ---------------------------------------------------------------------------
class ResultatAnalyse(Base):
    __tablename__ = "resultat_analyse"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id"), nullable=False
    )
    type_analyse: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(String, nullable=True)
    resultats: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    statut: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'en_attente'")
    )
    date_realisation: Mapped[date | None] = mapped_column(Date, nullable=True)
    enregistre_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    patient: Mapped["Patient"] = relationship(
        "Patient", back_populates="resultats_analyses"
    )
    enregistre_par_user: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[enregistre_par]
    )


# ---------------------------------------------------------------------------
# ObservationClinique
# ---------------------------------------------------------------------------
class ObservationClinique(Base):
    __tablename__ = "observation_clinique"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id"), nullable=False
    )
    categorie: Mapped[str] = mapped_column(String, nullable=False)
    contenu: Mapped[str] = mapped_column(Text, nullable=False)
    utilisateur_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    horodatage: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    patient: Mapped["Patient"] = relationship(
        "Patient", back_populates="observations_cliniques"
    )
    utilisateur: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[utilisateur_id]
    )


# ---------------------------------------------------------------------------
# CategorieEpidemio
# ---------------------------------------------------------------------------
class CategorieEpidemio(Base):
    __tablename__ = "categorie_epidemio"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    nom: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    classifications: Mapped[list["ClassificationEpidemio"]] = relationship(
        "ClassificationEpidemio", back_populates="categorie", lazy="selectin"
    )
    alertes: Mapped[list["AlerteEpidemio"]] = relationship(
        "AlerteEpidemio", back_populates="categorie", lazy="selectin"
    )


# ---------------------------------------------------------------------------
# ClassificationEpidemio
# ---------------------------------------------------------------------------
class ClassificationEpidemio(Base):
    __tablename__ = "classification_epidemio"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id"), nullable=False
    )
    categorie_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categorie_epidemio.id"), nullable=False
    )
    diagnostique_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    patient: Mapped["Patient"] = relationship(
        "Patient", back_populates="classifications_epidemio"
    )
    categorie: Mapped["CategorieEpidemio"] = relationship(
        "CategorieEpidemio", back_populates="classifications"
    )
    diagnostique_par_user: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[diagnostique_par]
    )


# ---------------------------------------------------------------------------
# RecommandationClinique
# ---------------------------------------------------------------------------
class RecommandationClinique(Base):
    __tablename__ = "recommandation_clinique"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    patient_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("patient.id"), nullable=False
    )
    consultation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, unique=True
    )
    resultat_triage: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    diagnostics_differentiels: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    plan_traitement: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    sources_documentaires: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    donnees_ram_utilisees: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    date_ram: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    statut: Mapped[str] = mapped_column(
        String, nullable=False, server_default=text("'en_attente'")
    )
    validee_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    date_validation: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    motif_rejet: Mapped[str | None] = mapped_column(String, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    patient: Mapped["Patient"] = relationship(
        "Patient", back_populates="recommandations"
    )
    validee_par_user: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[validee_par]
    )


# ---------------------------------------------------------------------------
# DocumentConnaissances
# ---------------------------------------------------------------------------
class DocumentConnaissances(Base):
    __tablename__ = "document_connaissances"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    nom_fichier: Mapped[str] = mapped_column(String, nullable=False)
    format: Mapped[str] = mapped_column(String, nullable=False)
    taille_octets: Mapped[int] = mapped_column(Integer, nullable=False)
    s3_key: Mapped[str] = mapped_column(String, nullable=False)
    categorie: Mapped[str | None] = mapped_column(String, nullable=True)
    date_publication: Mapped[date | None] = mapped_column(Date, nullable=True)
    charge_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )

    # Relationships
    charge_par_user: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[charge_par]
    )


# ---------------------------------------------------------------------------
# DonneesRAM
# ---------------------------------------------------------------------------
class DonneesRAM(Base):
    __tablename__ = "donnees_ram"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    pathogene: Mapped[str] = mapped_column(String, nullable=False)
    antibiotique: Mapped[str] = mapped_column(String, nullable=False)
    taux_resistance: Mapped[float] = mapped_column(Float, nullable=False)
    date_mise_a_jour: Mapped[date | None] = mapped_column(Date, nullable=True)
    mis_a_jour_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )

    # Relationships
    mis_a_jour_par_user: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", foreign_keys=[mis_a_jour_par]
    )


# ---------------------------------------------------------------------------
# SeuilConfiguration
# ---------------------------------------------------------------------------
class SeuilConfiguration(Base):
    __tablename__ = "seuil_configuration"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    cle: Mapped[str] = mapped_column(String, nullable=False, unique=True)
    valeur: Mapped[float] = mapped_column(Float, nullable=False)
    valeur_min: Mapped[float] = mapped_column(Float, nullable=False)
    valeur_max: Mapped[float] = mapped_column(Float, nullable=False)
    modifie_par: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    modifie_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )


# ---------------------------------------------------------------------------
# JournalAudit
# ---------------------------------------------------------------------------
class JournalAudit(Base):
    __tablename__ = "journal_audit"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    utilisateur_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=True
    )
    type_action: Mapped[str] = mapped_column(String, nullable=False)
    entite_type: Mapped[str | None] = mapped_column(String, nullable=True)
    entite_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    correlation_id: Mapped[str | None] = mapped_column(String, nullable=True)
    horodatage: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()"), index=True
    )

    # Relationships
    utilisateur: Mapped["Utilisateur | None"] = relationship(
        "Utilisateur", back_populates="journal_audits"
    )


# ---------------------------------------------------------------------------
# AlerteEpidemio
# ---------------------------------------------------------------------------
class AlerteEpidemio(Base):
    __tablename__ = "alerte_epidemio"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    categorie_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categorie_epidemio.id"), nullable=False
    )
    nombre_cas: Mapped[int] = mapped_column(Integer, nullable=False)
    periode: Mapped[str] = mapped_column(String, nullable=False)
    declenchee_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    lue: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )

    # Relationships
    categorie: Mapped["CategorieEpidemio"] = relationship(
        "CategorieEpidemio", back_populates="alertes"
    )


# ---------------------------------------------------------------------------
# Notification
# ---------------------------------------------------------------------------
class Notification(Base):
    __tablename__ = "notification"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()")
    )
    utilisateur_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("utilisateur.id"), nullable=False
    )
    type: Mapped[str] = mapped_column(String, nullable=False)
    titre: Mapped[str] = mapped_column(String, nullable=False)
    message: Mapped[str] = mapped_column(String, nullable=False)
    lue: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    acquittee: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    entite_type: Mapped[str | None] = mapped_column(String, nullable=True)
    entite_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    cree_le: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("now()")
    )
    acquittee_le: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Relationships
    utilisateur: Mapped["Utilisateur"] = relationship(
        "Utilisateur", back_populates="notifications"
    )
