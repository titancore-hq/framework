# Third-party notices

Titanspan delegates dependency resolution, settings validation, and ASGI
hosting to the libraries listed below. These packages are installed as
dependencies; Titanspan does not copy their source code. Each release retains
its upstream license and attribution in its distribution.

The license audit reads the exact runtime dependency set from `uv.lock` and
fails when package metadata is missing or has an unreviewed license.

| Distribution | Locked version | License | Release record |
| --- | --- | --- | --- |
| annotated-doc | 0.0.7 | MIT | [PyPI](https://pypi.org/project/annotated-doc/0.0.7/) |
| annotated-types | 0.8.0 | MIT | [PyPI](https://pypi.org/project/annotated-types/0.8.0/) |
| AnyIO | 4.16.0 | MIT | [PyPI](https://pypi.org/project/anyio/4.16.0/) |
| Dishka | 1.10.1 | Apache-2.0 | [PyPI](https://pypi.org/project/dishka/1.10.1/) |
| FastAPI | 0.165.0 | MIT | [PyPI](https://pypi.org/project/fastapi/0.165.0/) |
| idna | 3.20 | BSD-3-Clause | [PyPI](https://pypi.org/project/idna/3.20/) |
| OpenTelemetry API | 1.45.2 | Apache-2.0 | [PyPI](https://pypi.org/project/opentelemetry-api/1.45.2/) |
| Pydantic | 2.14.4 | MIT | [PyPI](https://pypi.org/project/pydantic/2.14.4/) |
| pydantic-core | 2.50.5 | MIT | [PyPI](https://pypi.org/project/pydantic-core/2.50.5/) |
| Pydantic Settings | 2.16.3 | MIT | [PyPI](https://pypi.org/project/pydantic-settings/2.16.3/) |
| python-dotenv | 1.2.4 | BSD-3-Clause | [PyPI](https://pypi.org/project/python-dotenv/1.2.4/) |
| Starlette | 1.10.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/starlette/1.10.0/) |
| typing-extensions | 4.16.0 | PSF-2.0 | [PyPI](https://pypi.org/project/typing-extensions/4.16.0/) |
| typing-inspection | 0.4.5 | MIT | [PyPI](https://pypi.org/project/typing-inspection/0.4.5/) |
| asyncpg | 0.32.0 | Apache-2.0 | [PyPI](https://pypi.org/project/asyncpg/0.32.0/) |
| certifi | 2026.11.20 | MPL-2.0 | [PyPI](https://pypi.org/project/certifi/2026.11.20/) |
| greenlet | 3.5.6 | MIT AND PSF-2.0 | [PyPI](https://pypi.org/project/greenlet/3.5.6/) |
| h11 | 0.16.0 | MIT | [PyPI](https://pypi.org/project/h11/0.16.0/) |
| httpcore | 1.0.9 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpcore/1.0.9/) |
| httpx | 0.29.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpx/0.29.0/) |
| redis | 7.4.1 | MIT | [PyPI](https://pypi.org/project/redis/7.4.1/) |
| SQLAlchemy | 2.1.9 | MIT | [PyPI](https://pypi.org/project/SQLAlchemy/2.1.9/) |


The license inventory includes the locked AI extra. It checks compound
license expressions against the reviewed expression for each distribution.
It accepts the MIT license from the locked `taskiq-dependencies` and
`tiktoken` wheels after checking the version and license file hash.
Psycopg and its binary and pool distributions use LGPL-3.0-only.
