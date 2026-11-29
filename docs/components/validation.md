---
title: Request validation
---

Define request data with Pydantic and use the model in a FastAPI route.
FastAPI validates incoming data and exposes its schema in OpenAPI.

```python
from pydantic import BaseModel, Field


class DocumentRequest(BaseModel):
    title: str = Field(min_length=1)
```

Add a parameter annotated with `DocumentRequest` to an application
handler to validate its request body. Keep validation rules on native
Pydantic models and use FastAPI for response validation.
