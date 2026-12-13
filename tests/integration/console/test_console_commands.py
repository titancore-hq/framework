"""Exercise built-in commands with real PostgreSQL and application cleanup.

Native parsing, Alembic, ORM writes and dependency construction remain active.
"""

import shutil
from pathlib import Path
from typing import cast

import pytest
from tests.fixtures.maintenance_account import MaintenanceAccount
from tests.fixtures.record_seeder import RecordSeeder
from tests.fixtures.root_seeder import RootSeeder

from titancore import Application
from titancore.config import Repository
from titancore.container import Provider, Scope
from titancore.database import Database, DatabaseServiceProvider
from titancore.facades import Titan
from titancore.foundation.bootstrap import default_bootstrappers
from titancore.foundation.console import Kernel

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
MIGRATIONS = Path(__file__).parents[2] / "fixtures/feature_migrations"


async def test_console_migrations_seeders_and_environment(
    tmp_path: Path,
    isolated_postgres_url: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Run maintenance with fresh application resources for every command.

    Args:
        tmp_path: Owned application root.
        isolated_postgres_url: Owned PostgreSQL schema URL.
        capsys: Captured safe command output.
    """
    shutil.copytree(MIGRATIONS, tmp_path / "database/migrations")
    (tmp_path / ".env.example").write_text("OTHER=preserved\n")

    async def execute(*arguments: str) -> int:
        """Compose and shut down one independent console application.

        Args:
            arguments: Native command arguments.

        Returns:
            Kernel process status.
        """
        application = Application(tmp_path)
        application.bootstrap_with(default_bootstrappers())
        config = cast("Repository", application.make(Repository))
        config.set("database.seeder", RootSeeder)
        config.set("database.url", isolated_postgres_url)
        provider = Provider()
        provider.provide_service(RootSeeder, scope=Scope.APP)
        provider.provide_service(RecordSeeder, scope=Scope.APP)
        application.register(DatabaseServiceProvider(), provider)
        return await Kernel(application).run(arguments)

    assert await execute("env:setup") == 0
    original = (tmp_path / ".env").read_text()
    assert "APP_KEY=" in original
    assert await execute("env:setup") == 0
    assert (tmp_path / ".env").read_text() == original
    assert await execute("key:generate") == 0
    rotated = (tmp_path / ".env").read_text()
    assert rotated != original
    assert "OTHER=preserved" in rotated
    assert await execute("migrate:status") == 0
    assert "No migrations applied." in capsys.readouterr().out
    assert await execute("migrate") == 0
    assert await execute("migrate:status") == 0
    assert "feature_2" in capsys.readouterr().out
    assert await execute("db:seed") == 0
    database = Database(isolated_postgres_url)
    try:
        async with database.session() as session:
            assert await session.query(MaintenanceAccount).count() == 1
    finally:
        await database.dispose()
    assert await execute("migrate:rollback", "--step", "2") == 0
    assert await execute("migrate:status") == 0
    assert "No migrations applied." in capsys.readouterr().out


async def test_console_failure_reports_and_terminates(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Report callback failure through the shared exception boundary.

    Args:
        tmp_path: Isolated application root.
        capsys: Captured rendered console failure.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    stopped: list[bool] = []
    application.terminating(lambda _app: stopped.append(True))

    async def fail() -> None:
        """Simulate an application command failure.

        The kernel must still close the application lifecycle.
        """
        message = "Command failure."
        raise ValueError(message)

    kernel = Kernel(application)
    kernel.command("fail", fail)
    assert await kernel.run(["fail"]) == 1
    assert stopped == [True]
    assert "ValueError: Command failure." in capsys.readouterr().err


async def test_invalid_root_seeder_is_a_console_error(
    tmp_path: Path, isolated_postgres_url: str
) -> None:
    """Reject missing seeder configuration through the normal command boundary.

    Args:
        tmp_path: Isolated root.
        isolated_postgres_url: Owned PostgreSQL schema URL.
    """
    application = Application(tmp_path)
    application.bootstrap_with(default_bootstrappers())
    config = cast("Repository", application.make(Repository))
    config.set("database.url", isolated_postgres_url)
    application.register(DatabaseServiceProvider())
    assert await Kernel(application).run(["db:seed"]) == 1


async def test_programmatic_command_string(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Parse quoted command strings without starting a shell.

    Args:
        tmp_path: Owned application root.
        capsys: Native parser error output.
    """
    application = Application(tmp_path)
    kernel = Kernel(application)
    seen: list[str] = []
    command_status = 7
    usage_error = 2

    def record(name: str) -> int:
        """Record the argument supplied by the native parser.

        Args:
            name: Parsed argument. Shell characters remain literal.

        Returns:
            A distinct exit status from the nested command.
        """
        seen.append(name)
        return command_status

    async def outer() -> int:
        """Invoke one nested command with quoted argument text.

        Returns:
            The nested command exit status.
        """
        return await Titan.call('record "Ada Lovelace; echo ignored"')

    kernel.command("record {name}", record)
    kernel.command("outer", outer)
    async with application:
        assert await kernel.call("outer") == command_status
        assert seen == ["Ada Lovelace; echo ignored"]
        assert await kernel.call('record "unclosed') == usage_error
        assert "No closing quotation" in capsys.readouterr().err
        assert await kernel.call(["record", "Literal arg"]) == command_status
        assert seen[-1] == "Literal arg"
    assert await Kernel(Application(tmp_path)).run("--help") == 0
