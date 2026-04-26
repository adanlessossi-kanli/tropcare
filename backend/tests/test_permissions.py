"""Unit tests for the role-based permissions module."""


from app.auth.permissions import Permission, has_permission


class TestHasPermission:
    """Tests for has_permission()."""

    def test_medecin_can_create_patient(self):
        assert has_permission("medecin", Permission.CREER_PATIENT) is True

    def test_medecin_can_register_death(self):
        assert has_permission("medecin", Permission.ENREGISTRER_DECES) is True

    def test_medecin_cannot_manage_users(self):
        assert has_permission("medecin", Permission.GERER_UTILISATEURS) is False

    def test_medecin_cannot_manage_knowledge_base(self):
        assert has_permission("medecin", Permission.GERER_BASE_CONNAISSANCES) is False

    def test_medecin_can_view_own_audit_logs(self):
        assert has_permission("medecin", Permission.JOURNAUX_AUDIT_PROPRES) is True

    def test_medecin_cannot_view_all_audit_logs(self):
        assert has_permission("medecin", Permission.JOURNAUX_AUDIT_TOUS) is False

    def test_infirmier_can_create_patient(self):
        assert has_permission("infirmier", Permission.CREER_PATIENT) is True

    def test_infirmier_cannot_register_death(self):
        assert has_permission("infirmier", Permission.ENREGISTRER_DECES) is False

    def test_infirmier_cannot_view_audit_logs(self):
        assert has_permission("infirmier", Permission.JOURNAUX_AUDIT_PROPRES) is False
        assert has_permission("infirmier", Permission.JOURNAUX_AUDIT_TOUS) is False

    def test_infirmier_can_trigger_pipeline(self):
        assert has_permission("infirmier", Permission.DECLENCHER_PIPELINE) is True

    def test_admin_has_all_permissions(self):
        for perm in Permission:
            assert has_permission("administrateur", perm) is True, (
                f"administrateur should have {perm}"
            )

    def test_unknown_role_has_no_permissions(self):
        assert has_permission("unknown", Permission.CREER_PATIENT) is False

    def test_unknown_permission_string_returns_false(self):
        assert has_permission("medecin", "nonexistent_action") is False
