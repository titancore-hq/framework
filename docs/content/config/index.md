---
title: Configuration
---

Titanspan exports `Settings`, a small base class over Pydantic Settings.
Pydantic owns environment parsing, source selection, validation, and error
reporting. Define fields in an application-specific subclass.

```python
from pydantic_settings import SettingsConfigDict

from titanspan import Settings


class AppSettings(Settings):
    model_config = SettingsConfigDict(env_prefix="APP_")

    name: str = "Titanspan application"
    debug: bool = False
```

With this configuration, `APP_NAME` and `APP_DEBUG` are read by Pydantic
Settings. Pass a validated instance to `Application` to register it in the
Dishka application scope:

```python
from titanspan import Application

application = Application(settings=AppSettings())
```

No framework configuration files, mutable global settings repository, or
custom environment parser are included in the current foundation.
