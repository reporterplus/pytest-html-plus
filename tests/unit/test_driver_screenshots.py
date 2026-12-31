import os
from pathlib import Path
from unittest.mock import Mock

from pytest_html_plus.resolver_driver import (
    resolve_driver,
    screenshot_filename,
    take_screenshot_generic,
)


def test_resolve_driver_prefers_page_over_others():
    mock_driver = Mock()
    mock_driver.screenshot = Mock()

    item = Mock()
    item.funcargs = {"page": mock_driver, "driver": Mock(), "browser": Mock()}

    assert resolve_driver(item) is mock_driver


def test_resolve_driver_fallback_to_driver():
    mock_driver = Mock()
    mock_driver.screenshot = Mock()

    item = Mock()
    item.funcargs = {"driver": mock_driver}

    assert resolve_driver(item) is mock_driver


def test_resolve_driver_fallback_to_browser():
    mock_driver = Mock()
    mock_driver.screenshot = Mock()

    item = Mock()
    item.funcargs = {"browser": mock_driver}

    assert resolve_driver(item) is mock_driver


def test_resolve_driver_uses_page_for_screenshot_attr():
    mock_driver = Mock()
    mock_driver.screenshot = Mock()

    item = Mock()
    item.funcargs = {}
    item.page_for_screenshot = mock_driver

    assert resolve_driver(item) is mock_driver


def test_resolve_driver_fallback_on_object_with_screenshot_method():
    mock_driver = Mock()
    mock_driver.screenshot = Mock()
    item = Mock()
    item.funcargs = {"custom": mock_driver}
    item.page_for_screenshot = None
    assert resolve_driver(item) is mock_driver


def test_resolve_driver_fallback_on_object_with_save_screenshot():
    mock_driver = Mock()
    mock_driver.save_screenshot = Mock()
    item = Mock()
    item.funcargs = {"custom": mock_driver}
    item.page_for_screenshot = None
    assert resolve_driver(item) is mock_driver


def test_resolve_driver_returns_none_when_no_match():
    item = Mock()
    item.funcargs = {"x": object()}
    item.page_for_screenshot = None
    assert resolve_driver(item) is None


def test_take_screenshot_with_screenshot_method(tmp_path):
    captured_paths = []

    def fake_screenshot(path):
        captured_paths.append(path)
        Path(path).write_bytes(b"png-bytes")

    mock_driver = Mock()
    mock_driver.screenshot = Mock(side_effect=fake_screenshot)
    item = Mock()
    item.name = "test_case"
    item.nodeid = "test_example.py::test_case"

    result = take_screenshot_generic(str(tmp_path), item, mock_driver)

    expected_path = os.path.join(str(tmp_path), screenshot_filename(item.nodeid))
    assert len(captured_paths) == 1
    assert captured_paths[0] != expected_path
    assert Path(captured_paths[0]).parent == tmp_path
    assert not Path(captured_paths[0]).exists()
    assert result == expected_path
    assert Path(expected_path).read_bytes() == b"png-bytes"


def test_take_screenshot_with_save_screenshot_method(tmp_path):
    captured_paths = []

    def fake_save_screenshot(path):
        captured_paths.append(path)
        Path(path).write_bytes(b"png-bytes")
        return True

    mock_driver = Mock()
    if hasattr(mock_driver, "screenshot"):
        delattr(mock_driver, "screenshot")
    mock_driver.save_screenshot = Mock(side_effect=fake_save_screenshot)

    item = Mock()
    item.name = "test_case"
    item.nodeid = "test_example.py::test_case"

    result = take_screenshot_generic(str(tmp_path), item, mock_driver)

    expected_path = os.path.join(str(tmp_path), screenshot_filename(item.nodeid))
    assert len(captured_paths) == 1
    assert captured_paths[0] != expected_path
    assert not Path(captured_paths[0]).exists()
    assert result == expected_path
    assert Path(expected_path).read_bytes() == b"png-bytes"


def test_take_screenshot_raises_on_invalid_driver(tmp_path):
    mock_driver = object()  # No screenshot or save_screenshot
    item = Mock()
    item.name = "test_invalid"
    item.nodeid = "test_example.py::test_invalid"

    try:
        take_screenshot_generic(str(tmp_path), item, mock_driver)
    except RuntimeError as e:
        assert "no screenshot method" in str(e).lower()
    else:
        assert False, "Expected RuntimeError was not raised"

    assert list(tmp_path.iterdir()) == []


def test_take_screenshot_with_custom_path(tmp_path):
    custom_dir = tmp_path / "custom_dir"

    def fake_screenshot(path):
        Path(path).write_bytes(b"custom-png")

    mock_driver = Mock()
    mock_driver.screenshot = Mock(side_effect=fake_screenshot)

    item = Mock()
    item.name = "custom_test"
    item.nodeid = "test_example.py::custom_test"

    path = take_screenshot_generic(str(custom_dir), item, mock_driver)

    expected_path = os.path.join(str(custom_dir), screenshot_filename(item.nodeid))
    assert path == expected_path
    assert Path(expected_path).read_bytes() == b"custom-png"
    assert [p.name for p in custom_dir.iterdir()] == [screenshot_filename(item.nodeid)]
