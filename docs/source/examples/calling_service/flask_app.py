"""Call another service on behalf of a logged-in user (Flask)."""

import asyncio
import os
from typing import Any

import httpx
from flask import Flask, jsonify, request

from py_oidc_auth import FlaskOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = FlaskOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="sqlite+aiosqlite:///broker.db",
    broker_audience="freva-api",
)
app = Flask(__name__)
app.register_blueprint(auth.create_auth_blueprint(prefix="/api"))


@app.get("/api/jobs")
def jobs() -> Any:
    """Exchange the user's broker token for one of the HPC gateway."""
    header = request.headers.get("Authorization", "")
    bearer = header.removeprefix("Bearer ").strip()
    try:
        token = asyncio.run(
            auth.exchange_token(
                bearer, "hpc-gateway", scope="hpc-gateway-aud", host=request.host
            )
        )
    except InvalidRequest as exc:
        return jsonify(detail=exc.detail), exc.status_code
    headers = {"Authorization": f"Bearer {token.access_token}"}
    return jsonify(httpx.get(JOBS_URL, headers=headers).json())
