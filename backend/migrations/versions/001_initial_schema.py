"""Initial schema — all TropCare tables.

Revision ID: 001
Revises: None
Create Date: 2025-01-01 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- utilisateur ---
    op.create_table(
        "utilisateur",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("prenom", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("mot_de_passe_hash", sa.String(), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("actif", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("tentatives_echouees", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("verrouille", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("changement_mdp_requis", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
    )

    # --- session ---
    op.create_table(
        "session",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("utilisateur_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("refresh_token_hash", sa.String(), nullable=False),
        sa.Column("appareil_info", sa.String(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("expire_le", sa.DateTime(), nullable=False),
        sa.Column("revoquee", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"]),
    )

    # --- revocation_token ---
    op.create_table(
        "revocation_token",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("jeton_acces_jti", sa.String(), nullable=False),
        sa.Column("expire_le", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_revocation_token_jeton_acces_jti", "revocation_token", ["jeton_acces_jti"])

    # --- patient ---
    op.create_table(
        "patient",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("prenom", sa.String(), nullable=False),
        sa.Column("date_naissance", sa.Date(), nullable=False),
        sa.Column("sexe", sa.String(), nullable=False),
        sa.Column("telephone", sa.String(), nullable=True),
        sa.Column("adresse", sa.String(), nullable=True),
        sa.Column("motif_consultation", sa.String(), nullable=False),
        sa.Column("date_admission", sa.DateTime(), nullable=False),
        sa.Column("statut_prise_en_charge", sa.String(), server_default=sa.text("'en_attente'"), nullable=False),
        sa.Column("etablissement_destination", sa.String(), nullable=True),
        sa.Column("motif_sortie", sa.String(), nullable=True),
        sa.Column("date_sortie", sa.DateTime(), nullable=True),
        sa.Column("date_deces", sa.DateTime(), nullable=True),
        sa.Column("verrouille_ecriture", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("cree_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["cree_par"], ["utilisateur.id"]),
    )

    # --- patient_version ---
    op.create_table(
        "patient_version",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("patient_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("numero_version", sa.Integer(), nullable=False),
        sa.Column("donnees_snapshot", sa.dialects.postgresql.JSON(), nullable=False),
        sa.Column("modifie_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient.id"]),
        sa.ForeignKeyConstraint(["modifie_par"], ["utilisateur.id"]),
    )

    # --- resultat_analyse ---
    op.create_table(
        "resultat_analyse",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("patient_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("type_analyse", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("resultats", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("statut", sa.String(), server_default=sa.text("'en_attente'"), nullable=False),
        sa.Column("date_realisation", sa.Date(), nullable=True),
        sa.Column("enregistre_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient.id"]),
        sa.ForeignKeyConstraint(["enregistre_par"], ["utilisateur.id"]),
    )

    # --- observation_clinique ---
    op.create_table(
        "observation_clinique",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("patient_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("categorie", sa.String(), nullable=False),
        sa.Column("contenu", sa.Text(), nullable=False),
        sa.Column("utilisateur_id", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("horodatage", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient.id"]),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"]),
    )

    # --- categorie_epidemio ---
    op.create_table(
        "categorie_epidemio",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("nom", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("nom"),
    )

    # --- classification_epidemio ---
    op.create_table(
        "classification_epidemio",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("patient_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("categorie_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("diagnostique_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient.id"]),
        sa.ForeignKeyConstraint(["categorie_id"], ["categorie_epidemio.id"]),
        sa.ForeignKeyConstraint(["diagnostique_par"], ["utilisateur.id"]),
    )

    # --- recommandation_clinique ---
    op.create_table(
        "recommandation_clinique",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("patient_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("consultation_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("resultat_triage", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("diagnostics_differentiels", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("plan_traitement", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("sources_documentaires", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("donnees_ram_utilisees", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("date_ram", sa.DateTime(), nullable=True),
        sa.Column("statut", sa.String(), server_default=sa.text("'en_attente'"), nullable=False),
        sa.Column("validee_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("date_validation", sa.DateTime(), nullable=True),
        sa.Column("motif_rejet", sa.String(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("consultation_id"),
        sa.ForeignKeyConstraint(["patient_id"], ["patient.id"]),
        sa.ForeignKeyConstraint(["validee_par"], ["utilisateur.id"]),
    )

    # --- document_connaissances ---
    op.create_table(
        "document_connaissances",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("nom_fichier", sa.String(), nullable=False),
        sa.Column("format", sa.String(), nullable=False),
        sa.Column("taille_octets", sa.Integer(), nullable=False),
        sa.Column("s3_key", sa.String(), nullable=False),
        sa.Column("categorie", sa.String(), nullable=True),
        sa.Column("date_publication", sa.Date(), nullable=True),
        sa.Column("charge_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["charge_par"], ["utilisateur.id"]),
    )

    # --- donnees_ram ---
    op.create_table(
        "donnees_ram",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("pathogene", sa.String(), nullable=False),
        sa.Column("antibiotique", sa.String(), nullable=False),
        sa.Column("taux_resistance", sa.Float(), nullable=False),
        sa.Column("date_mise_a_jour", sa.Date(), nullable=True),
        sa.Column("mis_a_jour_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["mis_a_jour_par"], ["utilisateur.id"]),
    )

    # --- seuil_configuration ---
    op.create_table(
        "seuil_configuration",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("cle", sa.String(), nullable=False),
        sa.Column("valeur", sa.Float(), nullable=False),
        sa.Column("valeur_min", sa.Float(), nullable=False),
        sa.Column("valeur_max", sa.Float(), nullable=False),
        sa.Column("modifie_par", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("modifie_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cle"),
        sa.ForeignKeyConstraint(["modifie_par"], ["utilisateur.id"]),
    )

    # --- journal_audit ---
    op.create_table(
        "journal_audit",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("utilisateur_id", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("type_action", sa.String(), nullable=False),
        sa.Column("entite_type", sa.String(), nullable=True),
        sa.Column("entite_id", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("details", sa.dialects.postgresql.JSON(), nullable=True),
        sa.Column("correlation_id", sa.String(), nullable=True),
        sa.Column("horodatage", sa.DateTime(), nullable=False, server_default=sa.text("now()")),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"]),
    )
    op.create_index("ix_journal_audit_horodatage", "journal_audit", ["horodatage"])

    # --- alerte_epidemio ---
    op.create_table(
        "alerte_epidemio",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("categorie_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("nombre_cas", sa.Integer(), nullable=False),
        sa.Column("periode", sa.String(), nullable=False),
        sa.Column("declenchee_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("lue", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["categorie_id"], ["categorie_epidemio.id"]),
    )

    # --- notification ---
    op.create_table(
        "notification",
        sa.Column("id", sa.dialects.postgresql.UUID(), nullable=False, server_default=sa.text("gen_random_uuid()")),
        sa.Column("utilisateur_id", sa.dialects.postgresql.UUID(), nullable=False),
        sa.Column("type", sa.String(), nullable=False),
        sa.Column("titre", sa.String(), nullable=False),
        sa.Column("message", sa.String(), nullable=False),
        sa.Column("lue", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("acquittee", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("entite_type", sa.String(), nullable=True),
        sa.Column("entite_id", sa.dialects.postgresql.UUID(), nullable=True),
        sa.Column("cree_le", sa.DateTime(), server_default=sa.text("now()"), nullable=False),
        sa.Column("acquittee_le", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["utilisateur_id"], ["utilisateur.id"]),
    )

    # --- Default data: epidemiological categories ---
    categorie_epidemio_table = sa.table(
        "categorie_epidemio",
        sa.column("nom", sa.String),
    )
    op.bulk_insert(
        categorie_epidemio_table,
        [
            {"nom": "paludisme"},
            {"nom": "fièvre typhoïde"},
            {"nom": "choléra"},
            {"nom": "méningite"},
            {"nom": "tuberculose"},
            {"nom": "VIH/SIDA"},
            {"nom": "dengue"},
            {"nom": "fièvre de Lassa"},
        ],
    )

    # --- Default data: threshold configuration ---
    seuil_configuration_table = sa.table(
        "seuil_configuration",
        sa.column("cle", sa.String),
        sa.column("valeur", sa.Float),
        sa.column("valeur_min", sa.Float),
        sa.column("valeur_max", sa.Float),
    )
    op.bulk_insert(
        seuil_configuration_table,
        [
            {"cle": "Seuil_Similarite", "valeur": 0.75, "valeur_min": 0.5, "valeur_max": 0.95},
            {"cle": "Seuil_Resistance", "valeur": 0.30, "valeur_min": 0.10, "valeur_max": 0.50},
            {"cle": "Seuil_Alerte_Epidemiologique", "valeur": 10, "valeur_min": 1, "valeur_max": 100},
        ],
    )


def downgrade() -> None:
    op.drop_table("notification")
    op.drop_table("alerte_epidemio")
    op.drop_index("ix_journal_audit_horodatage", table_name="journal_audit")
    op.drop_table("journal_audit")
    op.drop_table("seuil_configuration")
    op.drop_table("donnees_ram")
    op.drop_table("document_connaissances")
    op.drop_table("recommandation_clinique")
    op.drop_table("classification_epidemio")
    op.drop_table("categorie_epidemio")
    op.drop_table("observation_clinique")
    op.drop_table("resultat_analyse")
    op.drop_table("patient_version")
    op.drop_table("patient")
    op.drop_index("ix_revocation_token_jeton_acces_jti", table_name="revocation_token")
    op.drop_table("revocation_token")
    op.drop_table("session")
    op.drop_table("utilisateur")
