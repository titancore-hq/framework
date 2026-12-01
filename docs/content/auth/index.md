---
title: Authentication
---

Titanspan authenticates API requests with signed JWT bearer tokens through
PyJWT. The guard verifies passwords through the hashing module. Applications
own account persistence and decide which accounts remain eligible.

Implement `Authenticatable` and `UserProvider` from
`titanspan.contracts.auth`. Account objects expose
`get_auth_identifier() -> str` and `get_auth_password() -> str`.
The password method returns the stored encoded hash.

The provider implements two asynchronous methods.

- `retrieve_by_id(identifier)` returns an eligible account or `None`.
- `retrieve_by_credentials(credentials)` looks up an eligible account using
  application login fields and returns the account or `None`.

The guard removes the plain password before calling the credentials lookup.
Applications can use SQLAlchemy queries in their provider. Disabled and
deleted accounts should return `None`. The guard reloads eligibility for every
bearer authentication.

Register your provider instance and the framework service providers after
configuration bootstrap.

```python
from typing import cast

from titanspan.config import Repository
from titanspan.contracts.auth import UserProvider
from titanspan.auth import AuthServiceProvider
from titanspan.authorization import AuthorizationServiceProvider
from titanspan.facades import Env
from titanspan.hashing import HashingServiceProvider

config = cast(Repository, app["config"])
config.set("auth.jwt.secret", Env.get("JWT_SECRET"))
app.instance(UserProvider, users)
app.register(HashingServiceProvider())
app.register(AuthServiceProvider())
app.register(AuthorizationServiceProvider())
```

Here `app` is the bootstrapped application and `users` is your account
provider. Read the signing key from the process environment or a secret
manager. HS256 requires at least 32 bytes of secret key material.

Save public JWT settings in `config/auth.yaml`.

```yaml
jwt:
  algorithm: HS256
  issuer: titanspan
  audience: api
  ttl: 3600
```

The TTL is measured in seconds. Supported algorithms are HS256, RS256, and
ES256. For asymmetric algorithms, `secret` contains the private signing PEM
and `public_key` contains the public verification PEM. The decoder pins the
configured algorithm and requires subject, issuer, audience, issued time,
not-before time, expiration, and token identifier claims.

Issue tokens from your own login route.

```python
from titanspan.auth.exceptions import AuthenticationError
from titanspan.facades import Auth, Route

async def login(credentials: dict[str, object]) -> dict[str, str]:
    token = await Auth.attempt(credentials)
    if token is None:
        raise AuthenticationError
    return {"access_token": token, "token_type": "Bearer"}

Route.post("/login", login)
```

`attempt` returns a token or `None`. `Auth.login(user)` issues a token for an
account the caller has already authenticated. Token issuance does not select
a current request user.

Protect a route or group with `Authenticate()`.

```python
from titanspan.auth import Authenticate
from titanspan.facades import Auth, Route

async def profile() -> dict[str, str | None]:
    return {"id": await Auth.id()}

Route.get("/profile", profile).middleware(Authenticate())
```

Clients send `Authorization: Bearer <token>`. The middleware sets
`request.state.user` and scopes `Auth.user()`, `Auth.id()`, and
`Auth.check()` to the handler. Missing or invalid credentials receive HTTP
401 with a bearer challenge. The context is restored when the handler
completes or raises.

`Auth.authenticate(token)` verifies a token and retrieves its account without
selecting request identity. Background operations can use
`with guard.using(user)` after resolving `await Auth.guard()`.

Access tokens remain valid until expiration while their account remains
eligible. Refresh tokens and token revocation storage are future work.
Applications own login rate limiting and account recovery.
