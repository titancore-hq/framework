"""Invoke the framework's native Alembic environment.

The fixture retains only application revision definitions.
"""

from titancore.database.migrations import run_environment

run_environment()
