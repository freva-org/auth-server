"""A service that trusts two identity providers and exchanges tokens (Tornado)."""

import os

import tornado.web

from py_oidc_auth import IdentityProvider, IDToken, TornadoOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

auth = TornadoOIDCAuth(
    providers=[
        IdentityProvider(
            "https://kc-a.example.org/realms/hpc/.well-known/openid-configuration",
            audience="hpc-gateway",
            allowed_clients=["freva"],
            claims={"roles": ["hpc-user"]},
            # The service's own client at kc-a: lets it exchange tokens.
            client_id="hpc-gateway",
            client_secret=os.environ["HPC_GATEWAY_SECRET"],
        ),
        # No client of the service at kc-b: its tokens pass required(),
        # but are not exchanged.
        IdentityProvider(
            "https://kc-b.example.org/realms/main/.well-known/openid-configuration",
            audience="hpc-gateway",
        ),
    ],
)


class JobsHandler(tornado.web.RequestHandler):
    @auth.required()
    async def get(self, token: IDToken) -> None:
        """Checked against the provider the token's ``iss`` names."""
        self.write({"user": token.preferred_username or token.sub})


class TokensHandler(tornado.web.RequestHandler):
    async def post(self) -> None:
        """Exchange the user token a caller sent (no ``required()`` here)."""
        header = self.request.headers.get("Authorization", "")
        bearer = header.removeprefix("Bearer ").strip()
        try:
            exchanged = await auth.exchange_subject_token(bearer)
            user = await auth.verify_token(exchanged.access_token, check_client=False)
        except InvalidRequest as exc:
            self.set_status(exc.status_code)
            self.write({"detail": exc.detail})
            return
        self.write({"user": user.preferred_username or user.sub})


def make_app() -> tornado.web.Application:
    return tornado.web.Application(
        [(r"/jobs", JobsHandler), (r"/tokens", TokensHandler)]
    )
