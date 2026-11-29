import uuid

from locust import HttpUser, between, task


class QueryMindUser(HttpUser):
    """Simulates a signed-in user asking questions against Olist."""

    wait_time = between(1.0, 2.0)

    def on_start(self) -> None:
        email = f"load_{uuid.uuid4().hex[:10]}@example.com"
        reg = self.client.post(
            "/api/auth/register",
            json={"email": email, "password": "password123", "name": "Load User"},
        )
        if reg.status_code not in (200, 201):
            raise RuntimeError(f"Register failed: {reg.status_code} {reg.text}")
        self.token = reg.json()["access_token"]
        self.headers = {"Authorization": f"Bearer {self.token}"}

        ds_res = self.client.get("/api/datasources", headers=self.headers)
        ds_list = ds_res.json()
        olist = next(d for d in ds_list if d["name"].lower().startswith("olist"))

        conv_res = self.client.post(
            "/api/conversations",
            json={"datasource_id": olist["id"], "title": "Load test chat"},
            headers=self.headers,
        )
        if conv_res.status_code != 201:
            raise RuntimeError(f"Create conversation failed: {conv_res.status_code}")
        self.conv_id = conv_res.json()["id"]

    @task
    def ask_question(self) -> None:
        self.client.post(
            f"/api/conversations/{self.conv_id}/ask",
            json={"question": "How many orders are there in total?"},
            headers=self.headers,
            name="/api/conversations/[id]/ask",
        )
