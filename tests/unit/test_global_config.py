"""Tests for the global config module."""

import pytest

from slidedeckai import global_config


def test_get_log_level_default_when_not_set(monkeypatch) -> None:
    """The default log level is used when LOG_LEVEL is not set."""
    monkeypatch.delenv('LOG_LEVEL', raising=False)

    assert global_config.get_log_level() == global_config.DEFAULT_LOG_LEVEL


@pytest.mark.parametrize(
    'value, expected',
    [
        ('INFO', 'INFO'),
        ('warning', 'WARNING'),
        (' Error ', 'ERROR'),
        ('CRITICAL', 'CRITICAL'),
        ('debug', 'DEBUG'),
    ],
)
def test_get_log_level_from_env(monkeypatch, value: str, expected: str) -> None:
    """A valid LOG_LEVEL value is used, ignoring case and extra spaces."""
    monkeypatch.setenv('LOG_LEVEL', value)

    assert global_config.get_log_level() == expected


@pytest.mark.parametrize('value', ['', 'verbose', '10'])
def test_get_log_level_invalid_value_falls_back(monkeypatch, value: str) -> None:
    """An unknown LOG_LEVEL value falls back to the default log level."""
    monkeypatch.setenv('LOG_LEVEL', value)

    assert global_config.get_log_level() == global_config.DEFAULT_LOG_LEVEL
