"""Resolve declarative environment references with PyYAML's safe loader.

No Python objects or expressions are evaluated from configuration files.
"""

from typing import cast

from yaml import SafeLoader
from yaml.nodes import Node, SequenceNode

from titancore.support import Env


class YamlLoader(SafeLoader):
    """Load data using one application's environment repository.

    The environment directive accepts a variable name and scalar default.
    """

    def __init__(self, source: str, environment: Env) -> None:
        """Retain the already bootstrapped environment.

        Args:
            source: YAML document text.
            environment: Application-owned environment values.
        """
        super().__init__(source)
        self._environment = environment

    def construct_environment(self, node: Node) -> object:
        """Resolve one explicit environment reference without interpolation.

        Args:
            node: Sequence containing a variable name and scalar default.

        Returns:
            The environment value, converted according to its default.

        Raises:
            ValueError: The directive or configured value is invalid.
        """
        message = "Use !env [VARIABLE_NAME, scalar_default]."
        if not isinstance(node, SequenceNode):
            raise TypeError(message)
        values = cast("list[object]", self.construct_sequence(node))
        arity = 2
        if len(values) != arity or not isinstance(values[0], str):
            raise ValueError(message)
        name = values[0]
        default = values[1]
        if default is not None and not isinstance(
            default, (str, bool, int, float)
        ):
            raise ValueError(message)
        value = self._environment.get(name, default)
        if isinstance(default, bool):
            if not isinstance(value, bool):
                message = "Boolean environment values must be true or false."
                raise TypeError(message)
            return value
        if isinstance(default, int):
            return int(str(value))
        if isinstance(default, float):
            return float(str(value))
        if isinstance(default, str):
            return str(value)
        return value


YamlLoader.add_constructor("!env", YamlLoader.construct_environment)

__all__ = ["YamlLoader"]
