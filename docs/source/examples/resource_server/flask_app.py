"""A service that trusts two identity providers and exchanges tokens (Flask)."""

import asyncio
import os
from typing import Any

from flask import Flask, jsonify, request

from py_oidc_auth import FlaskOIDCAuth, IdentityProvider, IDToken
from py_oidc_auth.exceptions import InvalidRequest

auth = FlaskOIDCAuth(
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
app = Flask(__name__)


@app.get("/jobs")
@auth.required()
def jobs(token: IDToken) -> Any:
    """Checked against the provider the token's ``iss`` names."""
    return jsonify(user=token.preferred_username or token.sub)


async def exchange(bearer: str) -> IDToken:
    """The core is async: exchange, then check the new token."""
    exchanged = await auth.exchange_subject_token(bearer)
    return await auth.verify_token(exchanged.access_token, check_client=False)


@app.post("/tokens")
def tokens() -> Any:
    """Exchange the user token a caller sent (no ``required()`` here)."""
    header = request.headers.get("Authorization", "")
    try:
        user = asyncio.run(exchange(header.removeprefix("Bearer ").strip()))
    except InvalidRequest as exc:
        return jsonify(detail=exc.detail), exc.status_code
    return jsonify(user=user.preferred_username or user.sub)
