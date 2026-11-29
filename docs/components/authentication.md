---
title: Authentication
---

Pass `AuthProvider(settings, account_lookup, subject_lookup)` to the
standard bootstrap. Supply `AuthSettings` with an issuer, audience, and
a randomly generated signing key. Store password hashes with
`await Hash.make(password)`. See [hashing](hashing.md). The account lookup returns a `LoginRecord`
with its stored hash and trusted `Principal`. The subject lookup returns
the current principal or None for an inactive account.

Use `await Auth.attempt(credentials)` in a login endpoint. It returns an
expiring bearer token or None. Install FastAPI's
`Depends(require_user)` on protected endpoints, then use
`await Auth.user()` to read the verified principal in the request.
The application authorizes access to each resource. A token remains
usable until expiration while its subject remains active. Revocation
of individual tokens is outside this API.
