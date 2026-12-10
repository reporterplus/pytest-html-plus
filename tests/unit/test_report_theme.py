from base64 import b64decode
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from playwright.sync_api import expect, sync_playwright

from pytest_html_plus.generate_html_report import stable_test_anchor
from pytest_html_plus.similar_errors import annotate_similar_errors
from tests.unit.conftest import make_test_result


@pytest.fixture
def theme_report(reporter_factory):
    results = [
        make_test_result(
            nodeid=f"test_theme.py::test_{name}",
            test=f"test_{name}",
            status=status,
            **fields,
        )
        for name, status, fields in (
            (
                "pass",
                "passed",
                {"flaky": True, "links": ["https://example.test/issue"]},
            ),
            ("skip", "skipped", {}),
            ("error", "error", {}),
            (
                "fail",
                "failed",
                {
                    "error": "ValueError: invalid account name",
                    "trace": "test_theme.py line 3",
                    "stdout": "output",
                    "stderr": "error output",
                    "logs": ["log entry"],
                    "attempt_count": 2,
                    "attempts": [{"status": "failed", "error": "First attempt failed"}],
                },
            ),
            ("similar", "failed", {"error": "ValueError: invalid account name"}),
        )
    ]
    report = {"results": results}
    annotate_similar_errors(report)
    reporter = reporter_factory(results=results)
    reporter.similar_error_groups = report["similar_error_groups"]
    Path(reporter.screenshots_dir, "test_fail_failure.png").write_bytes(
        b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1PeAAAADElEQVR4nGP4z8AAAAMBAQDJ/pLvAAAAAElFTkSuQmCC"
        )
    )
    reporter.generate_html_report()
    return Path(reporter.output_dir, "report.html")


@pytest.fixture
def theme_page():
    with sync_playwright() as playwright:
        if not Path(playwright.chromium.executable_path).exists():
            pytest.skip("Install Chromium with python -m playwright install chromium")
        browser = playwright.chromium.launch()
        try:
            yield browser.new_page(color_scheme="dark")
        finally:
            browser.close()


@pytest.fixture
def hosted_report(theme_report):
    handler = partial(SimpleHTTPRequestHandler, directory=theme_report.parent)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/report.html"
        finally:
            server.shutdown()
            worker.join()


@pytest.mark.parametrize("local_file", [True, False], ids=["file", "hosted"])
def test_theme_defaults_to_light_and_resets_on_reload(
    theme_page, theme_report, local_file, request
):
    page = theme_page
    url = theme_report.as_uri()
    if not local_file:
        url = request.getfixturevalue("hosted_report")
        page.set_viewport_size({"width": 360, "height": 800})
    page.goto(url)

    toggle = page.get_by_role("button", name="Dark mode")
    body = page.locator("body")
    table = page.locator(".report-metadata table")
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(body).to_have_css("background-color", "rgb(250, 247, 242)")

    page.get_by_role("heading", name="Execution Metadata").click()
    toggle.focus()
    toggle.press("Space")
    expect(toggle).to_have_attribute("aria-pressed", "true")
    expect(body).to_have_css("background-color", "rgb(29, 26, 23)")
    expect(table).to_be_visible()

    page.emulate_media(color_scheme="light")
    expect(body).to_have_css("background-color", "rgb(29, 26, 23)")
    toggle.click()
    expect(body).to_have_css("background-color", "rgb(250, 247, 242)")
    toggle.click()
    page.reload()
    expect(toggle).to_have_attribute("aria-pressed", "false")
    expect(body).to_have_css("background-color", "rgb(250, 247, 242)")


def test_dark_palette_reaches_statuses_diagnostics_and_similar_errors(
    theme_page, theme_report
):
    page = theme_page
    page.goto(theme_report.as_uri())
    page.get_by_role("button", name="Dark mode").click()
    page.get_by_role("checkbox", name="Failed only").uncheck()

    for status, rgb in (
        ("passed", "32, 55, 42"),
        ("failed", "64, 38, 43"),
        ("skipped", "59, 49, 29"),
        ("error", "72, 40, 32"),
    ):
        expect(page.locator(f".header.{status}").first).to_have_css(
            "background-color", f"rgb({rgb})"
        )
    expect(page.locator(".is-flaky")).to_have_css("color", "rgb(255, 223, 161)")
    expect(page.locator(".test-tracking-link")).to_have_css(
        "color", "rgb(228, 243, 255)"
    )

    failed = page.locator("#" + stable_test_anchor("test_theme.py::test_fail"))
    failed.locator(".test-info").click()
    expect(failed.get_by_text("output", exact=True)).to_have_css(
        "background-color", "rgb(45, 41, 37)"
    )
    expect(failed.locator(".trace-content pre").first).to_have_css(
        "background-color", "rgb(72, 40, 32)"
    )
    failed.locator("details summary").click()
    expect(failed.get_by_text("First attempt failed")).to_have_css(
        "color", "rgb(255, 193, 195)"
    )

    screenshot = failed.get_by_role("img", name="Screenshot")
    assert screenshot.evaluate("img => img.complete && img.naturalWidth === 1")
    expect(screenshot).to_have_css("filter", "none")
    screenshot.click()
    expect(screenshot).to_have_class("fullscreen")
    expect(screenshot).to_have_css("filter", "none")
    screenshot.click()

    failed.locator(".similar-errors-badge").click()
    dialog = page.get_by_role("dialog", name="Similar errors in this report")
    expect(dialog).to_have_css("background-color", "rgb(38, 34, 30)")
    dialog.get_by_role("link", name="test_similar").click()
    expect(dialog).to_be_hidden()
    expect(page.locator(".deep-link-target")).to_have_attribute(
        "id", stable_test_anchor("test_theme.py::test_similar")
    )
    expect(page.get_by_role("button", name="Dark mode")).to_have_attribute(
        "aria-pressed", "true"
    )


@pytest.mark.parametrize("dark", [False, True], ids=["desktop-light", "mobile-dark"])
def test_report_header_and_footer_links(theme_page, theme_report, dark):
    page = theme_page
    marketplace = (
        "https://marketplace.visualstudio.com/items"
        "?itemName=reporterplus.pytest-html-plus-vscode"
    )
    repository = "https://github.com/reporterplus/pytest-html-plus"
    organization = "https://github.com/reporterplus"
    external_requests = []
    page.context.on(
        "request",
        lambda request: (
            external_requests.append(request.url)
            if request.url.startswith(("http:", "https:"))
            else None
        ),
    )
    for destination in (marketplace, repository, organization):
        page.context.route(destination, lambda route: route.fulfill(body="Destination"))
    if dark:
        page.set_viewport_size({"width": 360, "height": 800})

    page.goto(theme_report.as_uri())
    toggle = page.get_by_role("button", name="Dark mode")
    if dark:
        toggle.click()
        page.get_by_role("heading", name="Execution Metadata").click()

    link = page.get_by_role("link", name="Open the free VS Code extension in a new tab")
    repository_link = page.get_by_role(
        "link", name="Open the pytest-html-plus repository on GitHub in a new tab"
    )
    footer = page.get_by_role("contentinfo")
    footer_link = footer.get_by_role("link", name="reporterplus")
    table = page.locator(".report-metadata table")
    expect(footer).to_have_text("Built by reporterplus")
    expect(footer).to_have_css("text-align", "center")
    expect(repository_link).to_have_attribute(
        "title", "Support us with a star on GitHub"
    )
    expect(repository_link.locator("svg")).to_have_css("width", "18px")
    expect(link).to_have_attribute(
        "title", "Debug faster with the free VS Code extension"
    )
    expect(link.locator("svg")).to_have_css("width", "18px")
    assert external_requests == []

    toggle.focus()
    page.keyboard.press("Tab")
    expect(link).to_be_focused()
    expect(link).to_have_css("outline-style", "solid")

    page.keyboard.press("Tab")
    expect(repository_link).to_be_focused()
    expect(repository_link).to_have_css("outline-style", "solid")
    assert repository_link.bounding_box()["y"] == link.bounding_box()["y"]

    for outbound_link, destination in (
        (link, marketplace),
        (repository_link, repository),
        (footer_link, organization),
    ):
        with page.context.expect_page() as new_page:
            if dark:
                outbound_link.click()
            else:
                outbound_link.press("Enter")
        popup = new_page.value
        expect(popup.locator("body")).to_have_text("Destination")
        assert popup.url == destination
        assert popup.evaluate("window.opener") is None
        popup.close()

    assert external_requests == [marketplace, repository, organization]
    if dark:
        expect(table).to_be_visible()
    else:
        expect(table).to_be_hidden()

    page.locator("#universal-search").fill("no_test_matches_this")
    expect(page.locator(".test:visible")).to_have_count(0)
    expect(footer).to_be_visible()
    expect(footer).to_have_count(1)


def test_footer_is_visible_on_an_all_passing_report(
    theme_page, reporter_factory, passing_test_result
):
    reporter = reporter_factory(results=[passing_test_result])
    reporter.generate_html_report()
    theme_page.goto(Path(reporter.output_dir, "report.html").as_uri())
    expect(theme_page.locator(".report-summary.success")).to_be_visible()
    footer = theme_page.get_by_role("contentinfo")
    expect(footer).to_have_text("Built by reporterplus")
    expect(footer).to_be_visible()
