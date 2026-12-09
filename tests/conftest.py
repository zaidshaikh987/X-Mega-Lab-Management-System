"""Shared fixtures. Keep every fixture minimal and single-purpose."""

import pytest
from django.test import Client


@pytest.fixture
def client() -> Client:
    """Anonymous client."""
    return Client()
