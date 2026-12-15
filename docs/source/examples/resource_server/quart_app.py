"""A service that trusts two identity providers and exchanges tokens (Quart)."""

import os
from typing import Any

from quart import Quart, jsonify, request

from py_oidc_auth import IdentityProvider, IDToken, QuartOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

auth = QuartOIDCAuth(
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
app = Quart(__name__)


@app.get("/jobs")
@auth.required()
async def jobs(token: IDToken) -> Any:
    """Checked against the provider the token's ``iss`` names."""
    return jsonify(user=token.preferred_username or token.sub)


@app.post("/tokens")
async def tokens() -> Any:
    """Exchange the user token a caller sent (no ``required()`` here)."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        exchanged = await auth.exchange_subject_token(bearer.strip())
        user = await auth.verify_token(exchanged.access_token, check_client=False)
    except InvalidRequest as exc:
        return jsonify(detail=exc.detail), exc.status_code
    return jsonify(user=user.preferred_username or user.sub)
