"""Call another service on behalf of a logged-in user (Litestar)."""

import os
from typing import Any

import httpx
from litestar import Litestar, Request, get
from litestar.exceptions import HTTPException

from py_oidc_auth import LitestarOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = LitestarOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
    broker_audience="freva-api",
)


@get("/api/jobs")
async def jobs(request: Request[Any, Any, Any]) -> Any:
    """Exchange the user's broker token for one of the HPC gateway."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        token = await auth.exchange_token(
            bearer.strip(),
            "hpc-gateway",
            scope="hpc-gateway-aud",
            host=request.headers.get("host"),
        )
    except InvalidRequest as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    headers = {"Authorization": f"Bearer {token.access_token}"}
    async with httpx.AsyncClient() as client:
        answer = await client.get(JOBS_URL, headers=headers)
    return answer.json()


app = Litestar(route_handlers=[auth.create_auth_router(prefix="/api"), jobs])
