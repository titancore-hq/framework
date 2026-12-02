---
title: Configuration
---

Titancore keeps configuration in a small repository created by the
`LoadConfiguration` bootstrapper. The repository provides framework-style
dotted access while the bootstrapper loads trusted YAML files from the
application's `config/` directory.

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
