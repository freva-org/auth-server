"""Call another service on behalf of a logged-in user (Quart)."""

import os
from typing import Any

import httpx
from quart import Quart, jsonify, request

from py_oidc_auth import QuartOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = QuartOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
    broker_audience="freva-api",
)
app = Quart(__name__)
app.register_blueprint(auth.create_auth_blueprint(prefix="/api"))


@app.get("/api/jobs")
async def jobs() -> Any:
    """Exchange the user's broker token for one of the HPC gateway."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        token = await auth.exchange_token(
            bearer.strip(), "hpc-gateway", scope="hpc-gateway-aud", host=request.host
        )
    except InvalidRequest as exc:
        return jsonify(detail=exc.detail), exc.status_code
    headers = {"Authorization": f"Bearer {token.access_token}"}
    async with httpx.AsyncClient() as client:
        answer = await client.get(JOBS_URL, headers=headers)
    return jsonify(answer.json())
