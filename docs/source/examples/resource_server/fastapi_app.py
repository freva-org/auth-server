"""A service that trusts two identity providers and exchanges tokens (FastAPI)."""

import os
from typing import Dict, Optional

from fastapi import FastAPI, Header, HTTPException

from py_oidc_auth import FastApiOIDCAuth, IdentityProvider, IDToken
from py_oidc_auth.exceptions import InvalidRequest

auth = FastApiOIDCAuth(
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
app = FastAPI()


@app.get("/jobs")
async def jobs(token: IDToken = auth.required()) -> Dict[str, Optional[str]]:
    """Checked against the provider the token's ``iss`` names."""
    return {"user": token.preferred_username or token.sub}


@app.post("/tokens")
async def tokens(authorization: str = Header("")) -> Dict[str, Optional[str]]:
    """Exchange the user token a caller sent (no ``required()`` here)."""
    bearer = authorization.removeprefix("Bearer ").strip()
    try:
        exchanged = await auth.exchange_subject_token(bearer)
        user = await auth.verify_token(exchanged.access_token, check_client=False)
    except InvalidRequest as exc:
        raise HTTPException(exc.status_code, exc.detail)
    return {"user": user.preferred_username or user.sub}
