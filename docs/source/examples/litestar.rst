Litestar integration
====================

Install
^^^^^^^

Pick your installer:

.. tab-set::
    :sync-group: installer

    .. tab-item:: pip
        :sync: pip

        .. code-block:: console

           python -m pip install "py-oidc-auth[litestar]"

    .. tab-item:: uv
        :sync: uv

        .. code-block:: console

           uv add "py-oidc-auth[litestar]"

    .. tab-item:: pixi
        :sync: pixi

        .. code-block:: console

           pixi add py-oidc-auth-litestar

    .. tab-item:: conda
        :sync: conda

        .. code-block:: console

           conda install -c conda-forge py-oidc-auth-litestar

    .. tab-item:: mamba
        :sync: mamba

        .. code-block:: console

           mamba install -c conda-forge py-oidc-auth-litestar

    .. tab-item:: micromamba
        :sync: micromamba

        .. code-block:: console

           micromamba install -c conda-forge py-oidc-auth-litestar


Minimal application
^^^^^^^^^^^^^^^^^^^

.. code-block:: python

   from typing import Dict, List
   from litestar import Litestar, get
   from litestar.di import NamedDependency
   from py_oidc_auth import LitestarOIDCAuth, IDToken

   auth = LitestarOIDCAuth(
       client_id="my-client",
       client_secret="secret",
       discovery_url="https://idp.example.org/realms/demo/.well-known/openid-configuration",
       scopes="myscope profile email",
       audience="my-aud",
       broker_mode=True,
       broker_store_url="postgresql+asyncpg://user:pw@db/myapp",
       broker_audience="myapp-api",
       trusted_issuers=["https://other-instance.example.org"],
   )

   # Custom endpoint alongside the standard OIDC routes
   @get("/auth/v2/auth-ports")
   async def auth_ports() -> Dict[str, List[int]]:
       """Expose valid redirect ports for client discovery."""
       return {"valid_ports": [8080, 8443]}

   @get("/me", dependencies={"token": auth.required()})
   async def me(token: NamedDependency[IDToken]) -> Dict[str, str]:
       return {"sub": token.sub}

   # Combine the auth router with your own handlers
   app = Litestar(
       route_handlers=[
           auth.create_auth_router(prefix="/api"),
           auth_ports,
           me,
       ]
   )


Reusing database objects for token storage
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

When using `broker_mode=True` the Identity Provider (IdP) tokens will be stored
securely in a database. Instead of creating new database instances already
existing database objects can be used to create a
:class:`py_oidc_auth.broker.store.BrokerStore` object. The following example
uses an existing MongoDB connection:


.. code-block:: python

    from pymongo import AsyncMongoClient
    from py_oidc_auth import MongoDBBrokerStore, LitestarOIDCAuth

    mongo_client = AsyncMongoClient("mongodb://myser:mypass@host")
    auth = LitestarOIDCAuth(
       client_id="my-client",
       client_secret="secret",
       discovery_url="https://idp.example.org/realms/demo/.well-known/openid-configuration",
       scopes="myscope profile email",
       audience="my-aud",
       broker_mode=True,
       broker_store_obj=MongoDBBrokerStore(db=mongo_client["my-app"]),
       broker_audience="myapp-api",
       trusted_issuers=["https://other-instance.example.org"],
   )


Standard auth endpoints
^^^^^^^^^^^^^^^^^^^^^^^

The router created by :meth:`~py_oidc_auth.litestar_auth.LitestarOIDCAuth.create_auth_router`
exposes these endpoints by default:

.. http:get:: /auth/v2/login

   Starts the authorization code flow. Send ``code_challenge`` (S256) and
   ``state``; without them the server keeps the verifier in ``state``.

.. http:get:: /auth/v2/callback

   Receives ``code`` and ``state`` from the provider.

.. http:post:: /auth/v2/token

   Exchanges an authorization code (with ``code_verifier``), refreshes
   (``refresh_token``) or polls the device flow (``device_code``, with
   ``code_verifier``). Token responses include the provider's ``id_token``.

.. http:post:: /auth/v2/device

   Starts the device authorization flow; send ``code_challenge`` to bind it
   to your verifier.

.. http:get:: /auth/v2/logout

   Redirects to the provider logout endpoint. Pass ``id_token_hint`` to
   skip the provider's confirmation page.

.. http:get:: /auth/v2/userinfo

   Calls the provider userinfo endpoint.

.. http:get:: /api/auth/v2/.well-known/jwks.json

   Broker public key (broker mode only)



Notes
^^^^^

Litestar uses dependency injection.
``required()`` and ``optional()`` return :class:`litestar.di.Provide` objects.
Annotate the handler parameter as ``NamedDependency[IDToken]`` (or
``NamedDependency[Optional[IDToken]]`` with ``optional()``); plain ``IDToken``
is an inferred dependency, which Litestar 2.23 deprecates and 3.0 drops.
The auth router returned by ``create_auth_router`` is a standard
:class:`litestar.Router` that can be combined with other route handlers.



Calling another service for a logged-in user
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

In broker mode, :meth:`~py_oidc_auth.auth_base.OIDCAuth.exchange_token`
exchanges the user's session for a token of another service.  See
:ref:`the overview <token-exchange>` for what the Identity Provider must
allow.

.. literalinclude:: calling_service/litestar_app.py
   :language: python


Several Identity Providers and token exchange
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A service that only checks tokens can trust several Identity Providers
(``providers``), and exchange a user token that another service (the caller)
sends for one of its own client at the issuing provider
(:meth:`~py_oidc_auth.auth_base.OIDCAuth.exchange_subject_token`).  The route that
exchanges takes the ``Authorization`` header itself instead of
``required()``: the caller's token does not carry the claims yet, the
exchanged one does, so check that with
:meth:`~py_oidc_auth.auth_base.OIDCAuth.verify_token`.  Take the ``Request`` and read the header; turn ``InvalidRequest`` into an
``HTTPException``.
See :ref:`the overview <token-exchange>` for what the Identity Provider
must allow.

.. literalinclude:: resource_server/litestar_app.py
   :language: python


Request examples
^^^^^^^^^^^^^^^^

.. code-block:: text

   GET /api/auth/v2/login?redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback HTTP/1.1
   Host: app.example.org

.. code-block:: text

   GET /api/auth/v2/callback?code=abc&state=xyz HTTP/1.1
   Host: app.example.org

.. code-block:: text

   POST /api/auth/v2/token HTTP/1.1
   Host: app.example.org
   Content-Type: application/x-www-form-urlencoded

   code=abc&redirect_uri=https%3A%2F%2Fapp.example.org%2Fcallback&code_verifier=xyz
