# Third-party notices

Titancore delegates dependency resolution, YAML parsing, and ASGI hosting to
the libraries listed below. These packages are installed as
dependencies; Titancore does not copy their source code. Each release retains
its upstream license and attribution in its distribution.

The license audit reads the exact runtime dependency set from `uv.lock` and
fails when package metadata is missing or has an unreviewed license.

Psycopg and its binary distribution are licensed under LGPL-3.0-only. Titancore
does not copy or modify their source code; see the upstream
[Psycopg license](https://pypi.org/project/psycopg/3.3.9/) and
[binary package license](https://pypi.org/project/psycopg-binary/3.3.9/).

| Distribution         | Locked version | License                    | Release record                                                |
| -------------------- | -------------- | -------------------------- | ------------------------------------------------------------- |
| Alembic              | 1.20.1         | MIT                        | [PyPI](https://pypi.org/project/alembic/1.20.1/)              |
| annotated-doc        | 0.0.7          | MIT                        | [PyPI](https://pypi.org/project/annotated-doc/0.0.7/)         |
| annotated-types      | 0.8.0          | MIT                        | [PyPI](https://pypi.org/project/annotated-types/0.8.0/)       |
| AnyIO                | 4.16.0         | MIT                        | [PyPI](https://pypi.org/project/anyio/4.16.0/)                |
| Dishka               | 1.10.1         | Apache-2.0                 | [PyPI](https://pypi.org/project/dishka/1.10.1/)               |
| FastAPI              | 0.165.0        | MIT                        | [PyPI](https://pypi.org/project/fastapi/0.165.0/)             |
| greenlet             | 3.5.6          | MIT AND PSF-2.0            | [PyPI](https://pypi.org/project/greenlet/3.5.6/)              |
| idna                 | 3.20           | BSD-3-Clause               | [PyPI](https://pypi.org/project/idna/3.20/)                   |
| Mako                 | 1.4.3          | MIT                        | [PyPI](https://pypi.org/project/mako/1.4.3/)                  |
| MarkupSafe           | 3.0.4          | BSD-3-Clause               | [PyPI](https://pypi.org/project/MarkupSafe/3.0.4/)            |
| OpenTelemetry API    | 1.45.2         | Apache-2.0                 | [PyPI](https://pypi.org/project/opentelemetry-api/1.45.2/)    |
| pgvector             | 0.5.1          | MIT                        | [PyPI](https://pypi.org/project/pgvector/0.5.1/)              |
| Psycopg              | 3.3.9          | LGPL-3.0-only              | [PyPI](https://pypi.org/project/psycopg/3.3.9/)               |
| Psycopg binary       | 3.3.9          | LGPL-3.0-only              | [PyPI](https://pypi.org/project/psycopg-binary/3.3.9/)        |
| Pydantic             | 2.14.4         | MIT                        | [PyPI](https://pypi.org/project/pydantic/2.14.4/)             |
| pydantic-core        | 2.50.5         | MIT                        | [PyPI](https://pypi.org/project/pydantic-core/2.50.5/)        |
| python-dotenv        | 1.2.4          | BSD-3-Clause               | [PyPI](https://pypi.org/project/python-dotenv/1.2.4/)         |
| PyYAML               | 6.0.4          | MIT License                | [PyPI](https://pypi.org/project/PyYAML/6.0.4/)                |
| Redis                | 6.4.0          | MIT                        | [PyPI](https://pypi.org/project/redis/6.4.0/)                 |
| SQLAlchemy           | 2.1.9          | MIT                        | [PyPI](https://pypi.org/project/sqlalchemy/2.1.9/)            |
| Starlette            | 1.10.0         | BSD-3-Clause               | [PyPI](https://pypi.org/project/starlette/1.10.0/)            |
| typing-extensions    | 4.16.0         | PSF-2.0                    | [PyPI](https://pypi.org/project/typing-extensions/4.16.0/)    |
| typing-inspection    | 0.4.5          | MIT                        | [PyPI](https://pypi.org/project/typing-inspection/0.4.5/)     |
| aiobotocore          | 3.10.0         | Apache-2.0                 | [PyPI](https://pypi.org/project/aiobotocore/3.10.0/)          |
| aiohappyeyeballs     | 2.7.1          | PSF-2.0                    | [PyPI](https://pypi.org/project/aiohappyeyeballs/2.7.1/)      |
| aiohttp              | 3.14.5         | Apache-2.0 AND MIT         | [PyPI](https://pypi.org/project/aiohttp/3.14.5/)              |
| aioitertools         | 0.13.0         | MIT                        | [PyPI](https://pypi.org/project/aioitertools/0.13.0/)         |
| aiosignal            | 1.4.0          | Apache 2.0                 | [PyPI](https://pypi.org/project/aiosignal/1.4.0/)             |
| argon2-cffi          | 25.1.0         | MIT                        | [PyPI](https://pypi.org/project/argon2-cffi/25.1.0/)          |
| argon2-cffi-bindings | 26.2.0         | MIT                        | [PyPI](https://pypi.org/project/argon2-cffi-bindings/26.2.0/) |
| attrs                | 26.1.0         | MIT                        | [PyPI](https://pypi.org/project/attrs/26.1.0/)                |
| bcrypt               | 5.0.0          | Apache-2.0                 | [PyPI](https://pypi.org/project/bcrypt/5.0.0/)                |
| botocore             | 1.43.117       | Apache-2.0                 | [PyPI](https://pypi.org/project/botocore/1.43.117/)           |
| cffi                 | 2.1.1          | MIT-0                      | [PyPI](https://pypi.org/project/cffi/2.1.1/)                  |
| frozenlist           | 1.8.0          | Apache-2.0                 | [PyPI](https://pypi.org/project/frozenlist/1.8.0/)            |
| fsspec               | 2026.9.0       | BSD-3-Clause               | [PyPI](https://pypi.org/project/fsspec/2026.9.0/)             |
| jmespath             | 1.1.0          | MIT                        | [PyPI](https://pypi.org/project/jmespath/1.1.0/)              |
| multidict            | 7.2.1          | Apache-2.0                 | [PyPI](https://pypi.org/project/multidict/7.2.1/)             |
| propcache            | 0.5.4          | Apache-2.0                 | [PyPI](https://pypi.org/project/propcache/0.5.4/)             |
| pycparser            | 3.12           | BSD-3-Clause               | [PyPI](https://pypi.org/project/pycparser/3.12/)              |
| python-dateutil      | 2.9.0.post0    | Dual License               | [PyPI](https://pypi.org/project/python-dateutil/2.9.0.post0/) |
| s3fs                 | 2026.9.0       | BSD                        | [PyPI](https://pypi.org/project/s3fs/2026.9.0/)               |
| six                  | 1.17.0         | MIT                        | [PyPI](https://pypi.org/project/six/1.17.0/)                  |
| urllib3              | 2.8.0          | MIT                        | [PyPI](https://pypi.org/project/urllib3/2.8.0/)               |
| wrapt                | 2.5.2          | BSD-2-Clause               | [PyPI](https://pypi.org/project/wrapt/2.5.2/)                 |
| yarl                 | 1.25.1         | Apache-2.0                 | [PyPI](https://pypi.org/project/yarl/1.25.1/)                 |
| PyJWT                | 2.15.1         | MIT                        | [PyPI](https://pypi.org/project/PyJWT/2.15.1/)                |
| cryptography         | 50.0.2         | Apache-2.0 OR BSD-3-Clause | [PyPI](https://pypi.org/project/cryptography/50.0.2/)         |
| python-multipart     | 0.0.34         | Apache-2.0                 | [PyPI](https://pypi.org/project/python-multipart/0.0.34/)     |
