"""Manual Similar Errors badge demo. Run with make demo-similar-errors."""

import os

import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SIMILAR_ERRORS_DEMO") != "1",
    reason="Intentional failures for manual Similar Errors inspection",
)


@pytest.mark.parametrize("page", ["login", "checkout", "search", "profile"])
def test_matching_account_errors(page):
    """Four matching failures should each display '3 similar'."""
    raise ValueError("Account service returned an invalid response")


@pytest.fixture
def unavailable_database():
    raise RuntimeError("Database connection refused for reporting service")


def test_database_setup_one(unavailable_database):
    pass


def test_database_setup_two(unavailable_database):
    pass


def test_unrelated_failure():
    """This distinct failure must not have a similarity badge."""
    raise AssertionError("Expected checkout total to include delivery")


def test_passing_control():
    """Passing tests must not have a similarity badge."""
    assert 2 + 2 == 4
