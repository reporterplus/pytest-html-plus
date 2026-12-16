import os
import re
import subprocess
import sys

import pytest
from playwright.sync_api import expect


@pytest.mark.smoke
def test_generated_report_shows_passing_test(page, tmp_path):
    sample = tmp_path / "test_report_smoke.py"
    sample.write_text("def test_report_smoke():\n    assert True\n", encoding="utf-8")
    output = tmp_path / "html"

    # The nested pytest run is independent of the outer run's xdist workers and options.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PYTEST_XDIST_")
        and key not in {"PYTEST_ADDOPTS", "PYTEST_CURRENT_TEST"}
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            sample.name,
            f"--html-output={output}",
            "--should-open-report=never",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stdout + result.stderr

    report = output / "report.html"
    assert report.is_file(), result.stdout + result.stderr
    page.goto(report.as_uri())
    card = page.locator(
        '.test-card[data-nodeid="test_report_smoke.py::test_report_smoke"]'
    )
    failed_only = page.get_by_role("checkbox", name=re.compile(r"^Failed only"))
    expect(failed_only).to_be_checked()
    expect(card).to_be_hidden()
    failed_only.uncheck()

    header = card.locator(".header .test-info")
    expect(header).to_be_visible()
    expect(header).to_have_text(re.compile(r"\btest_report_smoke\b.*\bPASSED\b", re.S))
