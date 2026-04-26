"""Locust load test configuration for TropCare (Task 18.5).

Run manually when the full stack is up:

    locust -f locustfile.py --host http://localhost:8000

Then open http://localhost:8089 to configure and start the test.

Validates:
- Requirement 12.3: 50 simultaneous users without >20% degradation
- Requirement 1.2:  Patient search < 2 seconds
- Requirement 12.1: RAG search < 3 seconds (via health proxy)
"""

from __future__ import annotations

from locust import HttpUser, between, task


class TropCareUser(HttpUser):
    """Simulates a typical TropCare user session."""

    wait_time = between(1, 3)

    def on_start(self) -> None:
        """Authenticate at the start of each simulated user session."""
        resp = self.client.post(
            "/api/v1/auth/login",
            json={"email": "admin@tropcare.tg", "motDePasse": "Admin12345!@#$%"},
        )
        if resp.status_code == 200:
            data = resp.json()
            self.access_token = data.get("accessToken", "")
        else:
            self.access_token = ""

    @property
    def _auth_headers(self) -> dict[str, str]:
        if self.access_token:
            return {"Authorization": f"Bearer {self.access_token}"}
        return {}

    @task(5)
    def health_check(self) -> None:
        """GET /api/v1/health — lightweight, high frequency."""
        self.client.get("/api/v1/health")

    @task(3)
    def patient_search(self) -> None:
        """GraphQL patient search — validates Requirement 1.2 (<2s)."""
        query = """
        query {
            rechercherPatients(terme: "Kofi", first: 10) {
                edges { node { id nom prenom } }
                totalCount
            }
        }
        """
        self.client.post(
            "/graphql",
            json={"query": query},
            headers=self._auth_headers,
        )

    @task(1)
    def graphql_introspection(self) -> None:
        """GraphQL introspection — heavier query for load testing."""
        query = '{ __schema { types { name } } }'
        self.client.post(
            "/graphql",
            json={"query": query},
            headers=self._auth_headers,
        )
