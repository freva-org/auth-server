"""Call another service on behalf of a logged-in user (Tornado)."""

import json
import os

import httpx
import tornado.web

from py_oidc_auth import TornadoOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = TornadoOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
    broker_audience="freva-api",
)


class JobsHandler(tornado.web.RequestHandler):
    async def get(self) -> None:
        """Exchange the user's broker token for one of the HPC gateway."""
        header = self.request.headers.get("Authorization", "")
        bearer = header.removeprefix("Bearer ").strip()
        try:
            token = await auth.exchange_token(
                bearer,
                "hpc-gateway",
                scope="hpc-gateway-aud",
                host=self.request.host,
            )
        except InvalidRequest as exc:
            self.set_status(exc.status_code)
            self.write({"detail": exc.detail})
            return
        headers = {"Authorization": f"Bearer {token.access_token}"}
        async with httpx.AsyncClient() as client:
            answer = await client.get(JOBS_URL, headers=headers)
        self.set_header("Content-Type", "application/json")
        self.write(json.dumps(answer.json()))


def make_app() -> tornado.web.Application:
    return tornado.web.Application(
        [*auth.get_auth_routes(prefix="/api"), (r"/api/jobs", JobsHandler)]
    )
