"""Call another service on behalf of a logged-in user (Django).

``views.py`` and ``urls.py`` in one; the views are async.
"""

import os

import httpx
from django.http import HttpRequest, JsonResponse
from django.urls import include, path

from py_oidc_auth import DjangoOIDCAuth
from py_oidc_auth.exceptions import InvalidRequest

JOBS_URL = "https://hpc-gateway.example.org/api/v1/jobs"

auth = DjangoOIDCAuth(
    client_id="freva",
    client_secret=os.environ["FREVA_CLIENT_SECRET"],
    discovery_url="https://kc.example.org/realms/main/.well-known/openid-configuration",
    broker_mode=True,
    broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
    broker_audience="freva-api",
)


async def jobs(request: HttpRequest) -> JsonResponse:
    """Exchange the user's broker token for one of the HPC gateway."""
    bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
    try:
        token = await auth.exchange_token(
            bearer.strip(),
            "hpc-gateway",
            scope="hpc-gateway-aud",
            host=request.get_host(),
        )
    except InvalidRequest as exc:
        return JsonResponse({"detail": exc.detail}, status=exc.status_code)
    headers = {"Authorization": f"Bearer {token.access_token}"}
    async with httpx.AsyncClient() as client:
        answer = await client.get(JOBS_URL, headers=headers)
    return JsonResponse(answer.json(), safe=False)


urlpatterns = [
    path("api/", include(auth.get_urlpatterns())),
    path("api/jobs", jobs),
]
