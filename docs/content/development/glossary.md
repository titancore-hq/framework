---
title: Titancore glossary
---

Use these terms consistently. A definition does not imply an unimplemented
framework capability.

| Term                     | Definition                                                                                                          |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------- |
| Application              | The framework object that owns application paths, bootstrap composition, provider composition, and lifecycle.       |
| ASGI                     | The asynchronous server interface used by Python web applications.                                                  |
| Dependency injection     | Resolving required objects from registered providers. Titancore delegates this behavior to its configured resolver. |
| Provider                 | An object that declares application services and their scopes.                                                      |
| Scope                    | A dependency lifetime managed by the configured resolver.                                                           |
| Configuration repository | The bootstrap-created mapping that provides dotted configuration access.                                            |
| Skeleton                 | The official application repository that demonstrates the current framework foundation.                             |

Use `snake_case` for Python functions, methods, and attributes. Preserve the
spelling and capitalization of public identifiers.
