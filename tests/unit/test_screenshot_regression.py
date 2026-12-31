import json
import os
import subprocess
import sys
from html import escape
from pathlib import Path
from types import SimpleNamespace

import pytest

from pytest_html_plus.resolver_driver import (
    screenshot_filename,
    take_screenshot_generic,
)


@pytest.mark.parametrize(
    "nodeid",
    [
        "test_file.py::test_long[" + "a" * 300 + "]",
        "test_file.py::test_long[" + "界" * 300 + "]",
    ],
)
def test_screenshot_filename_is_bounded(tmp_path, nodeid):
    class FakePage:
        def screenshot(self, path):
            Path(path).write_bytes(b"png")

    item = SimpleNamespace(name=nodeid.split("::")[1], nodeid=nodeid)
    path = Path(take_screenshot_generic(str(tmp_path), item, FakePage()))
    assert path.is_file()
    assert len(path.name.encode("ascii")) <= 255
    assert path.name.endswith(".png")
    assert path.name == screenshot_filename(nodeid)


@pytest.mark.parametrize("workers", [0, 2])
def test_long_ids_and_capture_errors_do_not_interrupt_pytest(tmp_path, workers):
    # Same long prefix and different punctuation would collide after sanitizing.
    # Use explicit pytest IDs so newer pytest versions don't shorten them.
    ids = ["a" * 300 + "!", "a" * 300 + "?", "capture-error"]
    (tmp_path / "test_sample.py").write_text(
        f"""from pathlib import Path
import pytest

class FakePage:
    def __init__(self, value):
        self.value = value

    def screenshot(self, path):
        if self.value == 'capture-error':
            raise OSError('simulated capture error')
        Path(path).write_bytes(self.value.encode('ascii'))

@pytest.mark.parametrize('value', {ids!r}, ids={ids!r})
def test_long(driver, value):
    assert False, 'original assertion failure'

@pytest.fixture
def driver(value):
    return FakePage(value)

def test_other():
    assert True
""",
        encoding="utf-8",
    )
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("PYTEST_XDIST_")
        and key not in {"PYTEST_ADDOPTS", "PYTEST_CURRENT_TEST"}
    }
    cmd = [
        sys.executable,
        "-m",
        "pytest",
        "-q",
        "-n",
        str(workers),
        "--should-open-report=never",
        "--capture-screenshots=failed",
    ]
    run = subprocess.run(
        cmd, cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120
    )
    output = run.stdout + run.stderr
    assert run.returncode == 1, output
    assert "INTERNALERROR" not in output
    assert "3 failed, 1 passed" in output
    report = tmp_path / "report_output"
    data = json.loads((report / "final_report.json").read_text(encoding="utf-8"))
    by_id = {result["nodeid"]: result for result in data["results"]}
    html = (report / "report.html").read_text(encoding="utf-8")
    assert by_id["test_sample.py::test_other"]["status"] == "passed"
    names = []
    for value in ids:
        nodeid = f"test_sample.py::test_long[{value}]"
        result = by_id[nodeid]
        assert result["status"] == "failed"
        assert result["test"] == f"test_long[{value}]"
        assert (
            "original assertion failure" in result["trace"]
            or "original assertion failure" in result["error"]
        )
        card = html.split(f'data-nodeid="{escape(nodeid, quote=True)}"', 1)[1].split(
            'class="test test-card"', 1
        )[0]
        if value == "capture-error":
            assert not result["screenshot"]
            assert 'alt="Screenshot"' not in card
        else:
            name = Path(result["screenshot"]).name
            names.append(name)
            assert len(name.encode("ascii")) <= 255
            assert (report / "screenshots" / name).read_bytes() == value.encode("ascii")
            assert f'src="screenshots/{name}"' in card.replace("\\", "/")
    assert len(set(names)) == 2


def test_same_test_name_in_different_files_has_distinct_screenshots():
    first = screenshot_filename("test_first.py::test_same")
    second = screenshot_filename("test_second.py::test_same")
    assert first != second


def test_exact_screenshot_preferred_and_legacy_fallback_preserved(reporter_factory):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = "test_file.py::test_same"
    generated = screenshot_filename(nodeid)
    (screenshots / generated).write_bytes(b"generated")
    legacy = "test_same_failure.png"
    (screenshots / legacy).write_bytes(b"legacy")

    assert (
        Path(reporter.find_screenshot_and_copy("test_same", nodeid)).name == generated
    )
    assert (
        Path(
            reporter.find_screenshot_and_copy("test_same", "test_other.py::test_same")
        ).name
        == legacy
    )
    # The generated screenshot from another node ID must never match a legacy lookup.
    (screenshots / legacy).unlink()
    assert reporter.find_screenshot_and_copy("test", "test_other.py::test") is None


def test_manually_named_screenshot_with_generated_prefix(reporter_factory):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    manual = "pytest-html-plus-test_login.png"
    (screenshots / manual).write_bytes(b"manual screenshot")

    result = reporter.find_screenshot_and_copy("test_login", "test_file.py::test_login")

    assert result is not None
    assert Path(result).name == manual
    assert (Path(reporter.output_dir) / result).read_bytes() == b"manual screenshot"


def test_partial_screenshot_cleaned_up_on_exception(reporter_factory):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = "test_file.py::test_partial_failure"
    item = SimpleNamespace(name="test_partial_failure", nodeid=nodeid)

    class FakeDriver:
        def screenshot(self, path):
            Path(path).write_bytes(b"partial PNG data")
            raise OSError("Disk full")

    with pytest.raises(OSError, match="Disk full"):
        take_screenshot_generic(str(screenshots), item, FakeDriver())

    assert list(screenshots.iterdir()) == []
    assert reporter.find_screenshot_and_copy(item.name, nodeid) is None


@pytest.mark.parametrize("method_name", ["save_screenshot", "get_screenshot_as_file"])
def test_partial_screenshot_cleaned_up_when_driver_returns_false(
    reporter_factory, method_name
):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = f"test_file.py::test_false_{method_name}"
    item = SimpleNamespace(name=f"test_false_{method_name}", nodeid=nodeid)

    class FakeSeleniumDriver:
        pass

    def _capture(self, path):
        Path(path).write_bytes(b"partial PNG data")
        return False

    setattr(FakeSeleniumDriver, method_name, _capture)

    result = take_screenshot_generic(str(screenshots), item, FakeSeleniumDriver())

    assert result is None
    assert list(screenshots.iterdir()) == []
    assert reporter.find_screenshot_and_copy(item.name, nodeid) is None


def test_empty_screenshot_file_is_cleaned_up(reporter_factory):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = "test_file.py::test_empty_capture"
    item = SimpleNamespace(name="test_empty_capture", nodeid=nodeid)

    class EmptyDriver:
        def screenshot(self, path):
            Path(path).write_bytes(b"")

    result = take_screenshot_generic(str(screenshots), item, EmptyDriver())

    assert result is None
    assert list(screenshots.iterdir()) == []
    assert reporter.find_screenshot_and_copy(item.name, nodeid) is None


def test_partial_screenshot_cleaned_up_on_validation_error(
    reporter_factory, monkeypatch
):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = "test_file.py::test_validation_error"
    item = SimpleNamespace(name="test_validation_error", nodeid=nodeid)

    class FakeDriver:
        def screenshot(self, path):
            Path(path).write_bytes(b"partial PNG data")

    def fail_getsize(_path):
        raise OSError("stat failed")

    monkeypatch.setattr(os.path, "getsize", fail_getsize)

    with pytest.raises(OSError, match="stat failed"):
        take_screenshot_generic(str(screenshots), item, FakeDriver())

    assert list(screenshots.iterdir()) == []
    assert reporter.find_screenshot_and_copy(item.name, nodeid) is None


def test_partial_screenshot_cleaned_up_on_rename_error(reporter_factory, monkeypatch):
    reporter = reporter_factory()
    screenshots = Path(reporter.screenshots_dir)
    nodeid = "test_file.py::test_rename_error"
    item = SimpleNamespace(name="test_rename_error", nodeid=nodeid)

    class FakeDriver:
        def screenshot(self, path):
            Path(path).write_bytes(b"complete PNG data")

    def fail_replace(_src, _dst):
        raise OSError("rename failed")

    monkeypatch.setattr(os, "replace", fail_replace)

    with pytest.raises(OSError, match="rename failed"):
        take_screenshot_generic(str(screenshots), item, FakeDriver())

    assert list(screenshots.iterdir()) == []
    assert reporter.find_screenshot_and_copy(item.name, nodeid) is None
