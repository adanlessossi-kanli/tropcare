"""Converters from SQLAlchemy models to Strawberry GraphQL types."""

from __future__ import annotations

from typing import Any

from app.db import models as m
from app.graphql.types import (
    AlerteEpidemioType,
    AlerteResistanceType,
    CategorieEpidemioType,
    ClassificationEpidemioType,
    DiagnosticDifferentielType,
    DocumentConnaissancesType,
    DonneesRAMType,
    JournalAuditType,
    MedicamentType,
    NotificationType,
    ObservationCliniqueType,
    PatientType,
    PlanTraitementType,
    RecommandationCliniqueType,
    ResultatAnalyseType,
    ResultatTriageType,
    SeuilConfigurationType,
    SourceDocumentaireType,
    StatistiqueEpidemioType,
    UtilisateurType,
)


def _to_utilisateur(u: m.Utilisateur) -> UtilisateurType:
    return UtilisateurType(
        id=str(u.id),
        nom=u.nom,
        prenom=u.prenom,
        email=u.email,
        role=u.role,
        actif=u.actif,
    )


def _to_source_documentaire(src: dict[str, Any]) -> SourceDocumentaireType:
    return SourceDocumentaireType(
        document_id=str(src.get("document_id", "")),
        nom_document=src.get("nom_document", src.get("document_name", "")),
        categorie=src.get("categorie", src.get("category", "")),
        date_publication=src.get("date_publication"),
        score_similarite=src.get("score_similarite", src.get("similarity_score", 0.0)),
        extrait=src.get("extrait", src.get("content", "")),
    )


def _to_resultat_triage(data: dict[str, Any] | None) -> ResultatTriageType | None:
    if not data:
        return None
    sources = [_to_source_documentaire(s) for s in data.get("sources_documentaires", [])]
    return ResultatTriageType(
        niveau_gravite=data.get("niveau_gravite", "consultation_standard"),
        justification=data.get("justification", ""),
        sources_documentaires=sources,
    )


def _to_alerte_resistance(data: dict[str, Any]) -> AlerteResistanceType:
    return AlerteResistanceType(
        antibiotique=data.get("antibiotique", ""),
        pathogene=data.get("pathogene", ""),
        taux_resistance=data.get("taux_resistance", 0.0),
        seuil_resistance=data.get("seuil_resistance", 0.3),
        alternative_suggeree=data.get("alternative_suggeree", ""),
    )


def _to_medicament(data: dict[str, Any]) -> MedicamentType:
    return MedicamentType(
        nom=data.get("nom", ""),
        disponible_came=data.get("disponible_came", data.get("disponibleCAME", False)),
        alternative=data.get("alternative"),
    )


def _to_diagnostic_differentiel(data: dict[str, Any]) -> DiagnosticDifferentielType:
    sources = [_to_source_documentaire(s) for s in data.get("sources_documentaires", [])]
    return DiagnosticDifferentielType(
        nom=data.get("nom", ""),
        score_confiance=data.get("score_confiance", data.get("scoreConfiance", 0.0)),
        justification=data.get("justification", ""),
        sources_documentaires=sources,
    )


def _to_plan_traitement(data: dict[str, Any]) -> PlanTraitementType:
    sources = [_to_source_documentaire(s) for s in data.get("sources_documentaires", [])]
    alertes = [_to_alerte_resistance(a) for a in data.get("alertes_resistance", [])]
    medicaments = [_to_medicament(med) for med in data.get("medicaments", [])]
    return PlanTraitementType(
        diagnostic=data.get("diagnostic", ""),
        medicaments=medicaments,
        posologie=data.get("posologie", ""),
        duree=data.get("duree", ""),
        alertes_resistance=alertes,
        sources_documentaires=sources,
    )


def to_resultat_analyse(r: m.ResultatAnalyse) -> ResultatAnalyseType:
    user = _to_utilisateur(r.enregistre_par_user) if r.enregistre_par_user else None
    return ResultatAnalyseType(
        id=str(r.id),
        type_analyse=r.type_analyse,
        description=r.description or "",
        resultats=r.resultats or {},
        statut=r.statut,
        date_realisation=r.date_realisation,
        enregistre_par=user,
        cree_le=r.cree_le,
    )


def to_observation_clinique(o: m.ObservationClinique) -> ObservationCliniqueType:
    user = _to_utilisateur(o.utilisateur) if o.utilisateur else None
    return ObservationCliniqueType(
        id=str(o.id),
        categorie=o.categorie,
        contenu=o.contenu,
        utilisateur=user,
        horodatage=o.horodatage,
    )


def to_recommandation(r: m.RecommandationClinique) -> RecommandationCliniqueType:
    triage = _to_resultat_triage(r.resultat_triage)
    diags = [_to_diagnostic_differentiel(d) for d in (r.diagnostics_differentiels or [])]
    plans = [_to_plan_traitement(p) for p in (r.plan_traitement or [])]
    all_sources: list[SourceDocumentaireType] = []
    for s in (r.sources_documentaires or []):
        all_sources.append(_to_source_documentaire(s))
    validee_par = _to_utilisateur(r.validee_par_user) if r.validee_par_user else None
    return RecommandationCliniqueType(
        id=str(r.id),
        consultation_id=str(r.consultation_id),
        resultat_triage=triage,
        diagnostics_differentiels=diags,
        plan_traitement=plans,
        sources_documentaires=all_sources,
        date_ram=r.date_ram,
        statut=r.statut,
        validee_par=validee_par,
        date_validation=r.date_validation,
        motif_rejet=r.motif_rejet,
        cree_le=r.cree_le,
    )


def to_classification_epidemio(c: m.ClassificationEpidemio) -> ClassificationEpidemioType:
    return ClassificationEpidemioType(
        id=str(c.id),
        categorie=to_categorie_epidemio(c.categorie),
        cree_le=c.cree_le,
    )


def to_categorie_epidemio(c: m.CategorieEpidemio) -> CategorieEpidemioType:
    return CategorieEpidemioType(
        id=str(c.id),
        nom=c.nom,
        active=c.active,
    )


def to_patient(p: m.Patient) -> PatientType:
    return PatientType(
        id=str(p.id),
        nom=p.nom,
        prenom=p.prenom,
        date_naissance=p.date_naissance,
        sexe=p.sexe,
        telephone=p.telephone,
        adresse=p.adresse,
        motif_consultation=p.motif_consultation,
        date_admission=p.date_admission,
        statut_prise_en_charge=p.statut_prise_en_charge,
        resultats_analyses=[to_resultat_analyse(r) for r in p.resultats_analyses],
        observations_cliniques=[to_observation_clinique(o) for o in p.observations_cliniques],
        recommandations=[to_recommandation(r) for r in p.recommandations],
        classifications_epidemio=[to_classification_epidemio(c) for c in p.classifications_epidemio],
        version=p.version,
        cree_le=p.cree_le,
        modifie_le=p.modifie_le,
    )


def to_alerte_epidemio(a: m.AlerteEpidemio) -> AlerteEpidemioType:
    return AlerteEpidemioType(
        id=str(a.id),
        categorie=to_categorie_epidemio(a.categorie),
        nombre_cas=a.nombre_cas,
        periode=a.periode,
        declenchee_le=a.declenchee_le,
    )


def to_document_connaissances(d: m.DocumentConnaissances) -> DocumentConnaissancesType:
    user = _to_utilisateur(d.charge_par_user) if d.charge_par_user else None
    return DocumentConnaissancesType(
        id=str(d.id),
        nom_fichier=d.nom_fichier,
        format=d.format,
        taille_octets=d.taille_octets,
        categorie=d.categorie,
        date_publication=d.date_publication,
        charge_par=user,
        cree_le=d.cree_le,
    )


def to_donnees_ram(d: m.DonneesRAM) -> DonneesRAMType:
    return DonneesRAMType(
        id=str(d.id),
        pathogene=d.pathogene,
        antibiotique=d.antibiotique,
        taux_resistance=d.taux_resistance,
        date_mise_a_jour=d.date_mise_a_jour,
    )


def to_journal_audit(j: m.JournalAudit) -> JournalAuditType:
    user = _to_utilisateur(j.utilisateur) if j.utilisateur else None
    return JournalAuditType(
        id=str(j.id),
        utilisateur=user,
        type_action=j.type_action,
        entite_type=j.entite_type,
        entite_id=str(j.entite_id) if j.entite_id else None,
        details=j.details,
        correlation_id=j.correlation_id,
        horodatage=j.horodatage,
    )


def to_notification(n: m.Notification) -> NotificationType:
    return NotificationType(
        id=str(n.id),
        type=n.type,
        titre=n.titre,
        message=n.message,
        lue=n.lue,
        acquittee=n.acquittee,
        entite_type=n.entite_type,
        entite_id=str(n.entite_id) if n.entite_id else None,
        cree_le=n.cree_le,
        acquittee_le=n.acquittee_le,
    )


def to_seuil_configuration(s: m.SeuilConfiguration) -> SeuilConfigurationType:
    return SeuilConfigurationType(
        cle=s.cle,
        valeur=s.valeur,
        valeur_min=s.valeur_min,
        valeur_max=s.valeur_max,
    )


def to_statistique_epidemio(stat: dict) -> StatistiqueEpidemioType:
    return StatistiqueEpidemioType(
        categorie=to_categorie_epidemio(stat["categorie"]),
        nombre_cas=stat["nombre_cas"],
        periode=stat["periode"],
    )
