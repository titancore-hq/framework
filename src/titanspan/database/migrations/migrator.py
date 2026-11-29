"""Run native Alembic commands with the application's database URL.

The application owns the Alembic environment and revision files.
"""

from alembic import command
from alembic.config import Config

from titanspan.database.connection import database_url


class Migrator:
    """Use an application's existing Alembic configuration.

    These synchronous commands are intended for a console or setup process.
    """

    def __init__(self, config: Config, url: str) -> None:
        """Give Alembic the validated application connection URL.

        Args:
            config: Native Alembic configuration with a script directory.
            url: SQLAlchemy PostgreSQL URL with the Psycopg driver.
        """
        self.config = config
        value = database_url(url).render_as_string(hide_password=False)
        # Alembic uses ConfigParser. Preserve URL-encoded credentials.
        config.set_main_option("sqlalchemy.url", value.replace("%", "%%"))

    def revision(self, message: str) -> None:
        """Generate a native Alembic revision file.

        Args:
            message: Description stored in the revision.
        """
        command.revision(self.config, message=message)

    def upgrade(self, revision: str = "head") -> None:
        """Run native Alembic upgrades to a revision.

        Args:
            revision: Alembic revision identifier or target.
        """
        command.upgrade(self.config, revision)

    def downgrade(self, revision: str = "-1") -> None:
        """Run native Alembic downgrades to a revision.

        Args:
            revision: Alembic revision identifier or relative target.
        """
        command.downgrade(self.config, revision)

    def current(self) -> None:
        """Report the current native Alembic revision.

        Alembic writes the result to its configured output.
        """
        command.current(self.config)
