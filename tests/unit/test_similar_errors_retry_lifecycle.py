"""Manual retry lifecycle demo. Run with make demo-similar-errors-retry."""

import os

import pytest

pytestmark = [
    pytest.mark.skipif(
        os.getenv("RUN_SIMILAR_ERRORS_RETRY_DEMO") != "1",
        reason="Intentional retry failures for manual Similar Errors inspection",
    ),
    pytest.mark.flaky(reruns=2),
]

FINAL_ERROR = "Account service unavailable after retry exhaustion"
ERRORS = {
    "setup": (
        "Setup credentials could not be loaded",
        "Setup connection could not be established",
        FINAL_ERROR,
    ),
    "call": (
        "Account response contained an invalid payload",
        "Account response exceeded the request deadline",
        FINAL_ERROR,
    ),
    "teardown": (
        "Cleanup session could not be closed",
        "Cleanup resources could not be released",
        FINAL_ERROR,
    ),
}


def next_attempt(request, phase):
    key = f"_similar_errors_{phase}_attempt"
    attempt = getattr(request.node, key, 0) + 1
    setattr(request.node, key, attempt)
    return attempt


@pytest.fixture
def setup_fails(request):
    attempt = next_attempt(request, "setup")
    raise RuntimeError(ERRORS["setup"][attempt - 1])


def test_setup_fails_on_all_attempts(setup_fails):
    pytest.fail("The test body must not run when setup fails")


def test_call_fails_on_all_attempts(request):
    attempt = next_attempt(request, "call")
    raise RuntimeError(ERRORS["call"][attempt - 1])


@pytest.fixture
def teardown_fails(request):
    attempt = next_attempt(request, "teardown")
    yield attempt
    raise RuntimeError(ERRORS["teardown"][attempt - 1])


def test_teardown_fails_on_all_attempts(teardown_fails):
    assert teardown_fails in (1, 2, 3)
