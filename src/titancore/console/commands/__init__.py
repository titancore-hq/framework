"""Collect implemented framework console commands.

Application commands are declared separately by their console kernel.
"""

from titancore.console.commands.environment_setup import EnvironmentSetupCommand
from titancore.console.commands.key_generate import KeyGenerateCommand
from titancore.console.commands.migrate import MigrateCommand
from titancore.console.commands.migrate_rollback import MigrateRollbackCommand
from titancore.console.commands.migrate_status import MigrateStatusCommand
from titancore.console.commands.seed import SeedCommand

__all__ = [
    "EnvironmentSetupCommand",
    "KeyGenerateCommand",
    "MigrateCommand",
    "MigrateRollbackCommand",
    "MigrateStatusCommand",
    "SeedCommand",
]
