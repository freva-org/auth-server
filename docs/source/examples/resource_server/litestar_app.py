"""A service that trusts two identity providers and exchanges tokens (Litestar)."""

import os
from typing import Any, Dict, Optional

from litestar import Litestar, Request, get, post
from litestar.di import NamedDependency
from litestar.exceptions import HTTPException

from py_oidc_auth import IdentityProvider, IDToken, LitestarOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

auth = LitestarOIDCAuth(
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


@get("/jobs", dependencies={"token": auth.required()})
async def jobs(token: NamedDependency[IDToken]) -> Dict[str, Optional[str]]:
    """Checked against the provider the token's ``iss`` names."""
    return {"user": token.preferred_username or token.sub}


@post("/tokens", status_code=200)
async def tokens(request: Request[Any, Any, Any]) -> Dict[str, Optional[str]]:
    """Exchange the user token a caller sent (no ``required()`` here)."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        exchanged = await auth.exchange_subject_token(bearer.strip())
        user = await auth.verify_token(exchanged.access_token, check_client=False)
    except InvalidRequest as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    return {"user": user.preferred_username or user.sub}


app = Litestar(route_handlers=[jobs, tokens])
