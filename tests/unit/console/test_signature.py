"""Verify expressive command declarations use native parsing.

The adapter defines syntax while argparse owns validation and help.
"""

from argparse import ArgumentParser

import pytest

from titancore.console.signature import configure_signature

pytestmark = pytest.mark.unit


def test_signature_maps_arguments_options_and_aliases() -> None:
    """Parse conventional declarations without leaking parser plumbing to apps.

    Required inputs and invalid options retain native argparse behavior.
    """
    parser = ArgumentParser()
    configure_signature(
        parser, "sample {name} {other?} {--u|username=admin} {--force}"
    )
    values = parser.parse_args(["Ada", "--username", "viewer", "--force"])
    assert values.name == "Ada"
    assert values.other is None
    assert values.username == "viewer"
    assert values.force is True
    assert parser.parse_args(["Ada"]).username == "admin"
    assert parser.parse_args(["Ada", "-u", "short"]).username == "short"
    with pytest.raises(SystemExit):
        parser.parse_args([])
    with pytest.raises(ValueError, match="Malformed"):
        configure_signature(ArgumentParser(), "sample {broken")


def test_signature_array_and_default_arguments() -> None:
    """Delegate array positionals and positional defaults to argparse.

    No application-side argument coercion is required.
    """
    parser = ArgumentParser()
    configure_signature(parser, "sample {name=Guest} {tags*}")
    assert parser.parse_args(["Ada", "a", "b"]).tags == ["a", "b"]


def test_option_array() -> None:
    """Accumulate repeated option values using native argparse actions.

    Each invocation receives an independent list default.
    """
    parser = ArgumentParser()
    configure_signature(parser, "sample {--tag=*}")
    assert parser.parse_args(["--tag", "one", "--tag", "two"]).tag == [
        "one",
        "two",
    ]
    assert parser.parse_args([]).tag == []
