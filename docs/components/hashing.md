---
title: Hashing
---

Use `bootstrap()` to configure Argon2 password hashing. Store the encoded
hash in the account record and pass it to the authentication provider.

```python
from titanspan.facades import Hash

encoded = await Hash.make(password)
valid = await Hash.check(candidate, encoded)
if valid and Hash.needs_rehash(encoded):
    updated_hash = await Hash.make(candidate)
```

Verify a stored hash before calling `needs_rehash()`. Pwdlib owns the
algorithms and verification. Use pwdlib directly when an application
needs another supported operation.
