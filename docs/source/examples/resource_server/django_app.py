"""A service that trusts two identity providers and exchanges tokens (Django).

``views.py`` and ``urls.py`` in one; the views are async.
"""

import os

from django.http import HttpRequest, JsonResponse
from django.urls import path

from py_oidc_auth import DjangoOIDCAuth, IdentityProvider, IDToken
from py_oidc_auth.exceptions import InvalidRequest

auth = DjangoOIDCAuth(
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


@auth.required()
async def jobs(request: HttpRequest, token: IDToken) -> JsonResponse:
    """Checked against the provider the token's ``iss`` names."""
    return JsonResponse({"user": token.preferred_username or token.sub})


async def tokens(request: HttpRequest) -> JsonResponse:
    """Exchange the user token a caller sent (no ``required()`` here)."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        exchanged = await auth.exchange_subject_token(bearer.strip())
        user = await auth.verify_token(exchanged.access_token, check_client=False)
    except InvalidRequest as exc:
        return JsonResponse({"detail": exc.detail}, status=exc.status_code)
    return JsonResponse({"user": user.preferred_username or user.sub})


urlpatterns = [path("jobs", jobs), path("tokens", tokens)]
