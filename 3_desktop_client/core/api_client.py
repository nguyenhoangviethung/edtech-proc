from __future__ import annotations

import requests


class APIClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def post(self, path: str, json_payload: dict) -> dict:
        response = requests.post(f"{self.base_url}/{path.lstrip('/')}", json=json_payload, timeout=15)
        response.raise_for_status()
        return response.json()
