"""Call another service on behalf of a logged-in user (FastAPI)."""

import os
from typing import Any, Dict

import httpx
from fastapi import FastAPI, Header, HTTPException, Request

from py_oidc_auth import FastApiOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = FastApiOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
    broker_audience="freva-api",
)
app = FastAPI()
app.include_router(auth.create_auth_router(prefix="/api"))


@app.get("/api/jobs")
async def jobs(request: Request, authorization: str = Header("")) -> Any:
    """Exchange the user's broker token for one of the HPC gateway."""
    bearer = authorization.removeprefix("Bearer ").strip()
    try:
        token = await auth.exchange_token(
            bearer, "hpc-gateway", scope="hpc-gateway-aud", host=request.url.netloc
        )
    except InvalidRequest as exc:
        raise HTTPException(exc.status_code, exc.detail)
    headers: Dict[str, str] = {"Authorization": f"Bearer {token.access_token}"}
    async with httpx.AsyncClient() as client:
        answer = await client.get(JOBS_URL, headers=headers)
    return answer.json()
