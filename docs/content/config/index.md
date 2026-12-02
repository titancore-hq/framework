---
title: Configuration
---

Titancore keeps configuration in a small repository created by the
`LoadConfiguration` bootstrapper. The repository provides framework-style
dotted access while the bootstrapper loads trusted YAML files from the
application's `config/` directory. Trusted Python mappings are also supported.

For example, `config/app.yaml` can contain:

```yaml
name: Titancore application
debug: false
```

The application exposes that file as the `app` configuration group:

```python
from titancore import Application
from titancore.foundation.bootstrap import default_bootstrappers

application = Application()
application.bootstrap_with(default_bootstrappers())

assert application["config"]("app.name") == "Titancore application"
assert application["config"].boolean("app.debug") is False
```

After bootstrap, the same repository is available through the thin
`Config` facade. `Env` provides the corresponding environment repository
facade:

```python
from titancore.facades import Config, Env

assert Config.string("app.name") == "Titancore application"
assert Env.get("APP_ENV", "local") == "local"
```

Environment values are loaded separately by `LoadEnvironmentVariables`, which
creates and binds `application["env"]`. Configuration loading does not own
environment parsing or dependency resolution. The configured resolver receives
both repositories through the same application context as other providers.

## Environment-aware files

For defaults that depend on environment values, use `config/app.py`:

```python
from titancore.facades import Env

config = {
    "name": Env.string("APP_NAME", "My application"),
    "environment": Env.string("APP_ENV", "production"),
}
```

The environment bootstrap runs first. Process variables override dotenv
values. The configuration bootstrap evaluates each trusted Python file once
per application and imports its `config` mapping into the same repository.
Nested paths become dotted groups. A Python and YAML file cannot define the
same group; duplicate or invalid groups fail explicitly. Python configuration
is executable trusted application code, not an input format for remote data.

The composition root only creates the application, supplies bootstrappers and
registers providers. It does not repeat settings or overwrite file defaults.
YAML remains literal; there is no expression evaluator or automatic config
cache. Repository changes after bootstrap remain explicit application actions.
