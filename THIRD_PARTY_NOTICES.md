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
| certifi | 2026.11.20 | MPL-2.0 | [PyPI](https://pypi.org/project/certifi/2026.11.20/) |
| greenlet | 3.5.6 | MIT AND PSF-2.0 | [PyPI](https://pypi.org/project/greenlet/3.5.6/) |
| h11 | 0.16.0 | MIT | [PyPI](https://pypi.org/project/h11/0.16.0/) |
| httpcore | 1.0.9 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpcore/1.0.9/) |
| httpx | 0.29.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/httpx/0.29.0/) |
| redis | 7.4.1 | MIT | [PyPI](https://pypi.org/project/redis/7.4.1/) |
| SQLAlchemy | 2.1.9 | MIT | [PyPI](https://pypi.org/project/SQLAlchemy/2.1.9/) |
| Alembic | 1.20.1 | MIT | [PyPI](https://pypi.org/project/alembic/1.20.1/) |
| Mako | 1.4.3 | MIT | [PyPI](https://pypi.org/project/Mako/1.4.3/) |
| MarkupSafe | 3.0.4 | BSD-3-Clause | [PyPI](https://pypi.org/project/MarkupSafe/3.0.4/) |
| NumPy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | [PyPI](https://pypi.org/project/numpy/2.5.5/) |
| pgvector | 0.3.6 | MIT | [PyPI](https://pypi.org/project/pgvector/0.3.6/) |
| Psycopg | 3.3.9 | LGPL-3.0-only | [PyPI](https://pypi.org/project/psycopg/3.3.9/) |
| psycopg-binary | 3.3.9 | LGPL-3.0-only | [PyPI](https://pypi.org/project/psycopg-binary/3.3.9/) |
| Blinker | 1.9.0 | MIT | [PyPI](https://pypi.org/project/blinker/1.9.0/) |
| Cashews | 7.6.0 | MIT | [PyPI](https://pypi.org/project/cashews/7.6.0/) |
| fsspec | 2026.9.0 | BSD-3-Clause | [PyPI](https://pypi.org/project/fsspec/2026.9.0/) |
| more-itertools | 11.2.1 | MIT | [PyPI](https://pypi.org/project/more-itertools/11.2.1/) |
| pwdlib | 0.4.2 | MIT | [PyPI](https://pypi.org/project/pwdlib/0.4.2/) |
| PyJWT | 2.15.1 | MIT | [PyPI](https://pypi.org/project/pyjwt/2.15.1/) |
| structlog | 26.1.0 | MIT OR Apache-2.0 | [PyPI](https://pypi.org/project/structlog/26.1.0/) |

The license inventory includes the locked AI extra. It checks compound
license expressions against the reviewed expression for each distribution.
It accepts the MIT license from the locked `taskiq-dependencies` and
`tiktoken` wheels after checking the version and license file hash.
The AI profile also includes the native Psycopg pool and the retrieval
integration's transitive asyncpg dependency.
