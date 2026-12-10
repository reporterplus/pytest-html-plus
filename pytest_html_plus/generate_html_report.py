import argparse
import base64
import hashlib
import json
import os
import shutil
from datetime import datetime, timezone
from html import escape

from pytest_html_plus.compute_filter_counts import compute_filter_count
from pytest_html_plus.resolver_driver import sanitize_filename
from pytest_html_plus.utils import extract_error_block, extract_trace_block


def stable_test_anchor(nodeid):
    """Return a deterministic, URL-safe HTML anchor for a pytest nodeid."""
    digest = hashlib.sha256(str(nodeid).encode("utf-8")).hexdigest()[:32]
    return f"test-{digest}"


def main():
    parser = argparse.ArgumentParser(
        description="Generate HTML report from Playwright JSON report"
    )
    parser.add_argument("--report", required=True, help="Path to the JSON report file")
    parser.add_argument(
        "--screenshots",
        default="screenshots",
        help="Folder path where screenshots are saved",
    )
    parser.add_argument(
        "--output", default="report_output", help="Output folder for HTML report"
    )
    args = parser.parse_args()

    reporter = JSONReporter(
        report_path=args.report,
        screenshots_dir=args.screenshots,
        output_dir=args.output,
    )
    reporter.load_report()
    reporter.generate_html_report()


class JSONReporter:
    def __init__(
        self,
        report_path="final_report.json",
        screenshots_dir="screenshots",
        output_dir="report_output",
    ):
        self.similar_error_groups = {}
        self.filters = None
        self.parsed_data = None
        self.report_path = report_path
        self.screenshots_dir = screenshots_dir
        self.output_dir = output_dir
        self.results = {}
        self.attempt_counters = {}

    def load_report(self):
        with open(self.report_path) as f:
            data = json.load(f)
        if isinstance(data, dict) and "results" in data:
            self.similar_error_groups = data.get("similar_error_groups", {})
            self.results = data["results"]
            self.filters = data.get("filters", {})
        elif isinstance(data, list):
            self.results = data
            self.filters = {}
        else:
            raise ValueError("Unexpected report format.")

        metadata_path = os.path.join(
            os.path.dirname(self.report_path), "plus_metadata.json"
        )
        if os.path.exists(metadata_path):
            with open(metadata_path) as meta_file:
                self.metadata = json.load(meta_file)
        else:
            self.metadata = {}

    def log_result(
        self,
        test_name,
        nodeid,
        status,
        duration,
        trace=None,
        error=None,
        markers=None,
        filepath=None,
        lineno=None,
        stdout=None,
        stderr=None,
        screenshot=None,
        logs=None,
        worker=None,
        links=None,
        attempt=None,
    ):
        # Initialize test entry if not exists
        if nodeid not in self.results:
            self.results[nodeid] = {
                "test": test_name,
                "nodeid": nodeid,
                "status": status,
                "duration": duration,
                "trace": trace,
                "error": error,
                "markers": markers or [],
                "file": filepath,
                "line": lineno,
                "stdout": stdout,
                "stderr": stderr,
                "timestamp": datetime.now(timezone.utc)
                .isoformat()
                .replace("+00:00", "Z"),
                "screenshot": screenshot,
                "logs": logs or [],
                "worker": worker,
                "links": links,
                "attempts": [],
            }

        result = self.results[nodeid]
        result["attempt_count"] = len(result.get("attempts", []))
        if status:
            result["attempts"].append(
                {
                    "status": status,
                    "trace": trace,
                    "error": error,
                    "duration": duration,
                    "timestamp": datetime.now(timezone.utc)
                    .isoformat()
                    .replace("+00:00", "Z"),
                }
            )
        # Append attempt (only for call phase)
        if attempt:
            result["attempts"].append(attempt)

        # Always update latest state (last run wins)
        result["status"] = status
        result["duration"] = duration

        # Update trace/error only if present (avoid overwriting with None)
        if trace:
            result["trace"] = trace
        if error:
            result["error"] = error

        # Optional: update other fields if needed
        if stdout:
            result["stdout"] = stdout
        if stderr:
            result["stderr"] = stderr
        if screenshot:
            result["screenshot"] = screenshot
        if logs:
            result["logs"] = logs

    def write_report(self):
        dir_path = os.path.dirname(os.path.abspath(self.report_path))

        if dir_path and not os.path.exists(dir_path):
            os.makedirs(dir_path, exist_ok=True)

        if isinstance(self.results, dict):
            results_list = list(self.results.values())
        else:
            results_list = self.results

        data = {"filters": compute_filter_count(results_list), "results": results_list}

        try:
            with open(self.report_path, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            raise RuntimeError(
                f"Failed to write report to '{self.report_path}': {e}"
            ) from e

    def copy_all_screenshots(self):
        screenshots_output_dir = os.path.join(self.output_dir, "screenshots")
        os.makedirs(screenshots_output_dir, exist_ok=True)
        for root, _, files in os.walk(self.screenshots_dir):
            for file in files:
                if file.endswith(".png"):
                    src_path = os.path.join(root, file)
                    dest_path = os.path.join(screenshots_output_dir, file)
                    if not os.path.exists(dest_path):
                        shutil.copyfile(src_path, dest_path)

    def find_screenshot_and_copy(self, test_name):
        """
        We'll look for any .png file where test_name
        is contained in the filename (partial match)
        """
        screenshots_output_dir = os.path.join(self.output_dir, "screenshots")
        os.makedirs(screenshots_output_dir, exist_ok=True)
        for root, _, files in os.walk(self.screenshots_dir):
            for file in files:
                if file.endswith(".png") and test_name in file:
                    src_path = os.path.join(root, file)

                    dest_path = os.path.join(screenshots_output_dir, file)

                    shutil.copyfile(src_path, dest_path)

                    # Return relative path from output_dir for HTML src
                    return os.path.join("screenshots", file)
        return None

    def generate_copy_button(self, content, label):
        if isinstance(content, list):
            # Convert list to string (for logs)
            content_str = "\n".join(str(item) for item in content)
        elif content is None:
            content_str = ""
        else:
            content_str = str(content)

        # Encode content as base64 to avoid any JavaScript syntax issues
        content_b64 = base64.b64encode(content_str.encode("utf-8")).decode("ascii")
        return f"""<button class="inline-copy-btn" onclick="event.stopPropagation(); copyFromBase64('{content_b64}', this)" title="Copy {label}">
                    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                        <rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect>
                        <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path>
                    </svg>
                </button>
            """

    def generate_html_report(self):
        # Extract all unique markers
        ignore_markers = {"link"}
        all_markers = set()
        for test in self.results:
            for marker in test.get("markers", []):
                if marker not in ignore_markers:
                    all_markers.add(marker)

        html = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <style>
      :root {{ color-scheme: light; }}
      :root[data-theme="dark"] {{
        color-scheme: dark;
        --page: #1d1a17;
        --surface: #26221e;
        --panel: #2d2925;
        --raised: #39332d;
        --ink: #f2ebe2;
        --muted: #d4c9bd;
        --edge: #8e8072;
        --focus: #9ccaff;
        --link: #9ccaff;
        --visited: #d6bbff;
        --pass-bg: #20372a;
        --pass-fg: #a9e6bc;
        --pass-accent: #6bc487;
        --fail-bg: #40262b;
        --fail-fg: #ffc1c3;
        --fail-accent: #eb8c94;
        --skip-bg: #3b311d;
        --skip-fg: #f6d68e;
        --error-bg: #482820;
        --error-fg: #ffc6b0;
        --error-accent: #ed9b81;
        --blue-bg: #214d70;
        --blue-fg: #e4f3ff;
        --flaky-bg: #694719;
        --flaky-fg: #ffdfa1;
      }}
      [data-theme="dark"] a:link {{ color: var(--link); }}
      [data-theme="dark"] a:visited {{ color: var(--visited); }}
      .report-metadata-heading {{ display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 4px; }}
      .report-metadata-actions {{ display: flex; align-items: center; gap: 4px; }}
      .report-metadata-actions a:any-link {{ display: grid; place-items: center; width: 28px; height: 28px;
        border-radius: 4px; color: var(--link, #0065a9); }}
      #theme-toggle {{ font: inherit; font-size: .8rem; cursor: pointer; min-height: 28px; padding: 2px 8px;
        border: 1px solid var(--edge, #888); border-radius: 4px; background: var(--panel, #fff); color: var(--ink, #333); }}
      #theme-toggle[aria-pressed="true"] {{ background: var(--raised); }}
      #theme-toggle:focus-visible, .report-metadata-actions a:focus-visible, .report-footer a:focus-visible {{ outline: 2px solid var(--focus, #2563eb); outline-offset: 2px; }}
    
      body {{
  font-family: Arial, sans-serif;
  padding: 1rem;
  background: var(--page, #FAF7F2);
  color: var(--ink, #000);
}}
      .test {{
   border: 1px solid var(--edge, #D9C3A5);
  margin-bottom: 0.5rem;
  border-radius: 5px;
  background: var(--surface, #FDFBF7);
}}
      .header {{ padding: 0.5rem; cursor: pointer; display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap; }}
      .header.passed {{
  background: var(--pass-bg, #E1F3E8);
  color: var(--pass-fg, #1E6B3A);
  border-left: 4px solid var(--pass-accent, #2E7D32);
}}
      .header.failed {{
  background: var(--fail-bg, #FBE4E4);
  color: var(--fail-fg, #8B1E1E);
  border-left: 4px solid var(--fail-accent, #C62828);
}}
      .header.skipped {{
  background: var(--skip-bg, #fff8e1);
  color: var(--skip-fg, #925800);
}}
      .header.error {{
  background: var(--error-bg, #fdecea);
  color: var(--error-fg, #b71c1c);
}}
      .details {{ padding: 0.5rem 1rem; display: none; border-top: 1px solid var(--edge, #ddd); }}
      .toggle::before {{ content: "▶"; display: inline-block; margin-right: 0.5rem; transition: transform 0.3s ease; }}
      .header.expanded .toggle::before {{ transform: rotate(90deg); }}
      .checkbox-container {{ margin-bottom: 1rem; display: flex; flex-wrap: wrap; gap: 0.5rem; align-items: center; }}
      .details-content {{ display: flex; gap: 1rem; align-items: flex-start; }}
      .details-text {{ flex: 1; min-width: 0; }}
      .details-screenshot {{ flex-shrink: 0; margin: 1rem; box-shadow: 0 0 10px 0 rgba(0, 0, 0, 0.1); }}
      .details-screenshot img {{width: 300px; height: 200px; object-fit: contain; border: 1px solid var(--edge, #ccc); border-radius: 3px; background: var(--panel, #f8f8f8); cursor: pointer; transition: transform 0.2s ease; }}
      .details-screenshot img:hover {{  transform: scale(1.05); }}
      
      /* Handle content wrapping */
      .details-text {{ 
        word-wrap: break-word;
        overflow-wrap: break-word;
      }}
      
      /* Special handling for links and pre-formatted text */
      .details-text a {{ 
        word-break: break-all; 
      }}
      .details-text pre {{ 
        white-space: pre-wrap;
        max-width: 100%;
        word-break: break-all;  
      }}
    
      /* Mobile and tablet responsiveness */
      @media (max-width: 768px) {{
        .header {{ flex-direction: column; align-items: stretch; gap: 0.5rem; }}
        .header-section {{ justify-content: space-between; }}
        .test-info {{ min-width: auto; }}
        .meta {{ flex-direction: column; gap: 0.25rem; }}
        .badges-and-timing {{ justify-content: flex-start; flex-wrap: wrap; }}
        .badges-and-timing > * {{ margin-left: 0; margin-right: 0.5rem; }}
        
        .details-content {{ flex-direction: column; gap: 0.5rem; }}
        .details-screenshot {{ align-self: center; }}
        .details-screenshot img {{ width: 100%; max-width: 300px; height: auto; min-height: 150px; }}
        
        /* For Mobile URL handling */
        .header a {{ max-width: 100px; }}
        .nodeid-badge code {{ max-width: 200px; }}
      }}
      
      @media (max-width: 480px) {{
        .header {{ padding: 0.75rem 0.5rem; }}
        .details {{ padding: 0.5rem; }}
        .test-info strong {{ font-size: 0.9rem; }}
        .nodeid-badge code {{ font-size: 0.5em; }}
        .worker-id {{ font-size: 0.75em; }}
        .timestamp {{ font-size: 0.85em; }}
        
        .details-screenshot img {{ max-width: 100%; height: auto; min-height: 120px; }}
        
        .checkbox-container {{ flex-direction: column; gap: 0.5rem; }}
        .checkbox-container label {{ margin-left: 0 !important; }}
      }}
      .details-screenshot img.fullscreen {{ position: fixed; top: 50%; left: 50%; transform: translate(-50%, -50%) scale(1); width: auto; height: auto; max-width: 90vw; max-height: 90vh; z-index: 1000; background: var(--panel, white); box-shadow: 0 4px 20px rgba(0,0,0,0.5); border-radius: 8px; }}
      .fullscreen-overlay {{ position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; background: rgba(0,0,0,0.8); z-index: 999; display: none; }}  
      .search-container {{ margin-bottom: 1rem; }}
      .search-container input {{ box-sizing: border-box; border: 1px solid var(--edge, #ccc); }}
      .header-section {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
      .test-info {{ flex: 1; min-width: 200px; word-break: break-word; white-space: normal; }}
      .meta {{ justify-content: flex-start; flex: 1; word-break: break-word; white-space: normal; }}
      .badges-and-timing {{ justify-content: flex-end; flex-wrap: wrap; }}
      .timestamp {{ white-space: nowrap; font-weight: bold; }}
      .badges-and-timing > * {{ margin-left: 24px; }}
      
      /* Handle long URLs in header links */
      .header a {{ word-break: break-all; overflow-wrap: break-word; max-width: 150px; display: inline-block; }}
      .nodeid-badge code {{ word-break: break-all; overflow-wrap: break-word; max-width: 300px; }}
      
      .inline-copy-btn {{ cursor: pointer; background: none; border: 1px solid var(--edge, #ddd); border-radius: 3px; padding: 2px 4px; font-size: 0.8em; margin-left: 8px; color: var(--muted, #666); transition: all 0.2s ease; line-height: 1; }}
      .inline-copy-btn:hover {{ border-color: var(--muted, #999); background: var(--raised, #f5f5f5); color: var(--ink, #333); }}
      .test:target, .test.deep-link-target {{
        outline: 2px solid var(--focus, rgba(160, 130, 90, 0.4));
        outline-offset: 1px;
        box-shadow: 0 2px 8px rgba(80, 65, 45, 0.1);
      }}
      .test:focus-visible {{ outline: 2px solid var(--focus, #2563eb); outline-offset: 2px; }}
      .test {{ scroll-margin-top: 1rem; }}
      .details-text div pre {{ background: var(--panel, #f8fafc); border: 1px solid var(--edge, #e2e8f0); padding: 12px; border-radius: 4px; margin: 8px 0; font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace; font-size: 0.85em; line-height: 1.4; }}
      .details-text .error-content pre {{ background: var(--fail-bg, #f8fafc); border-left-color: var(--fail-accent, #e2e8f0); color: var(--fail-fg, #7f1d1d); }}
      .details-text .trace-content pre {{ background: var(--error-bg, #f8fafc); border-left-color: var(--error-accent, #e2e8f0); color: var(--error-fg, #9a3412); }}
      .details-text div strong {{ display: inline-flex; align-items: center; gap: 8px; margin-bottom: 8px; font-weight: 600; color: var(--ink, #374151); }}
      .trace-content strong, .error-content strong {{ margin-bottom: 12px; }}
      .report-metadata {{
        margin-bottom: 5px;
        font-family: sans-serif;
        background: var(--panel, #f2f4f7);
        border: 1px solid var(--edge, #ddd);
        border-radius: 3px;
        padding: 5px;
    }}

    .report-metadata summary {{
        font-size: 0.9em;
        cursor: pointer;
        margin-bottom: 5px;
    }}

    .report-metadata table {{
        width: 100%;
        border-collapse: collapse;
    }}
    
    .muted-hint code {{
  background: var(--raised, #f1f5f9);
  padding: 2px 4px;
  border-radius: 4px;
  font-size: 0.9em;
}}

    .report-metadata th, .report-metadata td {{
        text-align: left;
        padding: 8px;
        border-bottom: 1px solid var(--edge, #ddd);
    }}

    .report-metadata th {{
        background-color: var(--raised, #eee);
        width: 200px;
    }}
    .details-text details {{ margin-top:8px; border:1px solid var(--edge, #ddd); border-radius:4px; padding:6px; }}
    .nodeid-badge {{ display:flex; align-items:center; gap:6px; }}
    .nodeid-badge code {{ font-size:.6em; color:var(--muted, #555); }}
    .worker-id {{ background:var(--raised, #ddd); color:var(--ink, inherit); border-radius:3px; padding:2px 5px; font-size:.85em; font-weight:bold; }}
    .is-flaky, .header .test-tracking-link {{ padding:2px 6px; border-radius:3px; font-weight:bold; font-size:.85em; }}
    .is-flaky {{ background:var(--flaky-bg, #f39c12); color:var(--flaky-fg, #342000); }}
    .header a.test-tracking-link {{ background:var(--blue-bg, #3498db); color:var(--blue-fg, #09253c); text-decoration:none; margin-right:6px; }}
    .report-summary {{ padding:1rem; border:1px solid; border-radius:5px; margin-bottom:1rem; }}
    .report-summary.success {{ background:var(--pass-bg, #e6f4ea); border-color:var(--pass-accent, #2f7a33); }}
    .report-summary.failure {{ background:var(--error-bg, #fdecea); border-color:var(--error-accent, #a83232); }}
    .report-footer {{ margin-top: .75rem; text-align: center; font-size: .8rem; color: var(--muted, #555); }}
    .report-footer a:any-link {{ color: inherit; }}
    .hidden {{ display: none; }}
    </style>

    <script>
      function toggleTheme(button) {{
        const root = document.documentElement;
        const dark = root.dataset.theme !== 'dark';
        if (dark) root.dataset.theme = 'dark';
        else delete root.dataset.theme;
        button.setAttribute('aria-pressed', String(dark));
      }}

      function toggleDetails(headerElem) {{
        headerElem.classList.toggle('expanded');
        const details = headerElem.nextElementSibling;
        details.style.display = (details.style.display === 'block') ? 'none' : 'block';
      }}

      function copyFromBase64(base64Content, button) {{
        try {{
          const originalContent = button.innerHTML;
          // Decode base64 content for copy
          const decodedContent = atob(base64Content);
          navigator.clipboard.writeText(decodedContent).then(() => {{
            button.innerHTML = '<span style="color: var(--pass-fg, #2f7a33);">✓</span>';
            setTimeout(() => {{
              button.innerHTML = originalContent;
            }}, 1000);
          }}).catch(err => {{
            console.error("Copy failed:", err);
            button.innerHTML = '<span style="color: var(--fail-fg, #d32f2f);">✗</span>';
            setTimeout(() => {{
              button.innerHTML = originalContent;
            }}, 1000);
          }});
        }} catch (error) {{
          console.error("Copy button error:", error);
        }}
      }}

      function testLinkUrl(anchorId) {{
        const url = new URL(window.location.href);
        url.hash = anchorId;
        return url.href;
      }}

      async function copyTextToClipboard(text, button, successLabel = null, failureLabel = null) {{
        if (button.dataset.copyPending) return;
        button.dataset.copyPending = 'true';
        const originalContent = button.innerHTML;
        try {{
          await navigator.clipboard.writeText(text);
          if (successLabel) button.textContent = successLabel;
          else button.innerHTML = '<span style="color: var(--pass-fg, #2f7a33);">✓</span>';
        }} catch (error) {{
          console.error("Copy failed:", error);
          if (failureLabel) button.textContent = failureLabel;
          else button.innerHTML = '<span style="color: var(--fail-fg, #d32f2f);">✗</span>';
        }} finally {{
          setTimeout(() => {{
            button.innerHTML = originalContent;
            delete button.dataset.copyPending;
          }}, 1000);
        }}
      }}

      function copyTestLink(anchorId, button) {{
        try {{
          copyTextToClipboard(testLinkUrl(anchorId), button);
        }} catch (error) {{
          console.error("Copy link error:", error);
        }}
      }}

      function clearFiltersForDeepLink() {{
        const filterIds = [
          'failedOnlyCheckbox', 'errorOnlyCheckbox', 'skippedOnlyCheckbox',
          'untrackedOnlyCheckbox', 'flakyOnlyCheckbox'
        ];
        filterIds.forEach(id => {{
          const checkbox = document.getElementById(id);
          if (checkbox) checkbox.checked = false;
        }});
        document.querySelectorAll('.marker-filter input[type="checkbox"]')
          .forEach(checkbox => checkbox.checked = false);
        const searchInput = document.getElementById('universal-search');
        if (searchInput) searchInput.value = '';
        document.querySelectorAll('.test').forEach(test => test.style.display = 'block');
      }}

      function revealTestFromFragment() {{
        if (!window.location.hash) return;
        let anchorId;
        try {{
          anchorId = decodeURIComponent(window.location.hash.slice(1));
        }} catch (error) {{
          return;
        }}
        if (!anchorId.startsWith('test-')) return;
        const testCard = document.getElementById(anchorId);
        if (!testCard || !testCard.classList.contains('test')) return;

        clearFiltersForDeepLink();
        document.querySelectorAll('.test.deep-link-target')
          .forEach(test => test.classList.remove('deep-link-target'));
        testCard.classList.add('deep-link-target');

        const header = testCard.querySelector('.header');
        const details = testCard.querySelector('.details');
        if (header && details) {{
          header.classList.add('expanded');
          details.style.display = 'block';
        }}

        testCard.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
        testCard.focus({{ preventScroll: true }});
      }}

      function toggleFullscreen(img) {{
        const overlay = document.getElementById('fullscreen-overlay');
        if (img.classList.contains('fullscreen')) {{
          img.classList.remove('fullscreen');
          overlay.style.display = 'none';
          document.body.style.overflow = 'auto';
        }} else {{
          img.classList.add('fullscreen');
          overlay.style.display = 'block';
          document.body.style.overflow = 'hidden';
        }}
      }}

      function closeFullscreen() {{
        const fullscreenImg = document.querySelector('.details-screenshot img.fullscreen');
        const overlay = document.getElementById('fullscreen-overlay');
        
        if (fullscreenImg) {{
          fullscreenImg.classList.remove('fullscreen');
          overlay.style.display = 'none';
          document.body.style.overflow = 'auto';
        }}
      }}


      function toggleUntrackedOnly(checkbox) {{
        const testCards = document.querySelectorAll('.test-card');
        const skippedCheckbox = document.getElementById('skippedOnlyCheckbox');
        const failedCheckbox = document.getElementById('failedOnlyCheckbox');
        const flakyCheckbox = document.getElementById('flakyOnlyCheckbox');
        const errorCheckbox = document.getElementById('errorOnlyCheckbox');

        if (checkbox.checked) {{
          skippedCheckbox.checked = false;
          failedCheckbox.checked = false;
          errorCheckbox.checked = false;
          flakyCheckbox.checked = false;
          testCards.forEach(card => {{
            const hasLink = card.querySelector('a[href]');
            card.style.display = hasLink ? 'none' : 'block';
          }});
        }} else {{
          testCards.forEach(card => {{
            card.style.display = 'block';
          }});
        }}
      }}

      function toggleUntrackedInfo() {{
        const card = document.getElementById('untrackedInfoCard');
        card.style.display = card.style.display === 'none' ? 'block' : 'none';
      }}

      function toggleFlakyOnly(checkbox) {{
          const untrackedCheckbox = document.getElementById('untrackedOnlyCheckbox');
          const skippedCheckbox = document.getElementById('skippedOnlyCheckbox');
          const failedCheckbox = document.getElementById('failedOnlyCheckbox');
          const errorCheckbox = document.getElementById('errorOnlyCheckbox');
        const testElements = document.querySelectorAll('.test');
        if (checkbox.checked) {{
          skippedCheckbox.checked = false;
          failedCheckbox.checked = false;
          errorCheckbox.checked = false;
          untrackedCheckbox.checked = false;
          testElements.forEach(el => {{
            const isFlaky = el.querySelector('.is-flaky') !== null;
            el.style.display = isFlaky ? 'block' : 'none';
          }});
        }} else {{
          testElements.forEach(el => {{
            el.style.display = 'block';
          }});
        }}
      }}

      function toggleFailedOnly(failedCheckbox) {{
        const untrackedCheckbox = document.getElementById('untrackedOnlyCheckbox');
        const skippedCheckbox = document.getElementById('skippedOnlyCheckbox');
        const flakyCheckbox = document.getElementById('flakyOnlyCheckbox');
        const errorCheckbox = document.getElementById('errorOnlyCheckbox');
        const testElements = document.querySelectorAll('.test');
        if (failedCheckbox.checked) {{
          untrackedCheckbox.checked = false;
          skippedCheckbox.checked = false;
          flakyCheckbox.checked = false;
          errorCheckbox.checked = false;
          testElements.forEach(el => {{
            const header = el.querySelector('.header');
            const isFailed = header.classList.contains('failed');
            el.style.display = isFailed ? 'block' : 'none';
          }});
        }} else {{
          testElements.forEach(el => el.style.display = 'block');
        }}
        filterByMarkers(); // Reapply marker filter
      }}

      function toggleSkippedOnly(skippedCheckbox) {{
        const failedCheckbox = document.getElementById('failedOnlyCheckbox');
        const untrackedCheckbox = document.getElementById('untrackedOnlyCheckbox');
        const flakyCheckbox = document.getElementById('flakyOnlyCheckbox');
        const errorCheckbox = document.getElementById('errorOnlyCheckbox');
        const testElements = document.querySelectorAll('.test');

        if (skippedCheckbox.checked) {{
          failedCheckbox.checked = false;
          untrackedCheckbox.checked = false;
          flakyCheckbox.checked = false;
          errorCheckbox.checked = false;
          testElements.forEach(el => {{
            const header = el.querySelector('.header');
            const isSkipped = header.classList.contains('skipped');
            el.style.display = isSkipped ? 'block' : 'none';
          }});
        }} else {{
          testElements.forEach(el => el.style.display = 'block');
        }}

        filterByMarkers(); // Reapply marker filter
      }}

      function toggleErrorOnly(errorCheckbox) {{
        const failedCheckbox = document.getElementById('failedOnlyCheckbox');
        const untrackedCheckbox = document.getElementById('untrackedOnlyCheckbox');
        const flakyCheckbox = document.getElementById('flakyOnlyCheckbox');
        const skippedCheckbox = document.getElementById('skippedOnlyCheckbox');
        const testElements = document.querySelectorAll('.test');

        if (errorCheckbox.checked) {{
          failedCheckbox.checked = false;
          untrackedCheckbox.checked = false;
          flakyCheckbox.checked = false;
          skippedCheckbox.checked = false;
          testElements.forEach(el => {{
            const header = el.querySelector('.header');
            const isError = header.classList.contains('error');
            el.style.display = isError ? 'block' : 'none';
          }});
        }} else {{
          testElements.forEach(el => el.style.display = 'block');
        }}

        filterByMarkers();
      }}

      function initializeUniversalSearch() {{
          const searchInput = document.getElementById('universal-search');
          if (!searchInput) return;

          searchInput.addEventListener('input', function (e) {{
              const filter = e.target.value.toLowerCase();
              document.querySelectorAll('.test-card').forEach(card => {{
                  const name = card.getAttribute('data-name') || '';
                  const link = card.getAttribute('data-link') || '';
                  const error = card.getAttribute('data-error') || '';
                  const isVisible = name.toLowerCase().includes(filter) || link.toLowerCase().includes(filter) || error.toLowerCase().includes(filter);
                  card.style.display = isVisible ? '' : 'none';
              }});
          }});
        }}

      document.addEventListener('DOMContentLoaded', initializeUniversalSearch);

      function filterByMarkers() {{
        const selected = Array.from(document.querySelectorAll('.marker-filter input[type="checkbox"]:checked')).map(cb => cb.value);
        const failedOnly = document.getElementById('failedOnlyCheckbox').checked;
        const skippedOnly = document.getElementById('skippedOnlyCheckbox').checked;
        const errorOnly = document.getElementById('errorOnlyCheckbox').checked;

        document.querySelectorAll('.test').forEach(el => {{
          const header = el.querySelector('.header');
          const markers = el.getAttribute('data-markers').split(',');
          const isFailed = header.classList.contains('failed');
          const isSkipped = header.classList.contains('skipped');
          const isError = header.classList.contains('error');

          const showAllMarkers = selected.length === 0;
          const matchesMarker = showAllMarkers || selected.some(m => markers.includes(m));
          const matchesFailed = !failedOnly || isFailed;
          const matchesSkipped = !skippedOnly || isSkipped;
          const matchesError = !errorOnly || isError;

          el.style.display = (matchesMarker && matchesFailed && matchesSkipped && matchesError) ? 'block' : 'none';
        }});
      }}


      window.onload = function() {{
        const failedCheckbox = document.getElementById('failedOnlyCheckbox');
        const skippedCheckbox = document.getElementById('skippedOnlyCheckbox');
        const untrackedCheckbox = document.getElementById('untrackedOnlyCheckbox');
        const flakyCheckbox = document.getElementById('flakyOnlyCheckbox');
        const errorCheckbox = document.getElementById('errorOnlyCheckbox');
        failedCheckbox.checked = true;
        toggleFailedOnly(failedCheckbox);
        failedCheckbox.addEventListener('change', () => toggleFailedOnly(failedCheckbox));
        errorCheckbox.addEventListener('change', () => toggleErrorOnly(errorCheckbox));
        skippedCheckbox.addEventListener('change', () => toggleSkippedOnly(skippedCheckbox));
        untrackedCheckbox.addEventListener('change', () => toggleUntrackedOnly(untrackedCheckbox));
        flakyCheckbox.addEventListener('change', () => toggleFlakyOnly(flakyCheckbox));
        const markerCheckboxes = document.querySelectorAll('.marker-filter input[type="checkbox"]');
        markerCheckboxes.forEach(cb => cb.addEventListener('change', filterByMarkers));
        revealTestFromFragment();
        window.addEventListener('hashchange', revealTestFromFragment);
      }};
    </script>
    </head>
    <body>
    <div class="report-metadata">
    <div class="report-metadata-heading">
    <h2 onclick="this.parentElement.nextElementSibling.classList.toggle('hidden')" style="cursor: pointer; font-size: 12px; ">
        Execution Metadata (click to toggle)
         {self.generate_copy_button(self.metadata, "metadata")}
    </h2>
    <div class="report-metadata-actions">
    <button id="theme-toggle" type="button" aria-pressed="false" onclick="toggleTheme(this)">Dark mode</button>
    <a href="https://marketplace.visualstudio.com/items?itemName=reporterplus.pytest-html-plus-vscode"
       target="_blank" rel="noopener noreferrer" title="Debug faster with the free VS Code extension"
       aria-label="Open the free VS Code extension in a new tab">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor"
           stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <rect x="1.5" y="2.5" width="15" height="13" rx="2"/>
        <path d="M1.5 6h15M7 8.5l-2 2 2 2m4-4 2 2-2 2"/>
      </svg>
    </a>
    <a href="https://github.com/reporterplus/pytest-html-plus" target="_blank" rel="noopener noreferrer"
       title="Support us with a star on GitHub" aria-label="Open the pytest-html-plus repository on GitHub in a new tab">
      <svg width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor"
           stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M6 6v6m0 0v-1a3 3 0 0 1 3-3h1a3 3 0 0 0 3-3"/>
        <circle cx="6" cy="4" r="2"/><circle cx="6" cy="14" r="2"/><circle cx="13" cy="3" r="2"/>
      </svg>
    </a>
    </div>
    </div>
    <table class="hidden" style="margin-top:10px;">
        <tr><th>Title</th><td>{self.metadata.get("report_title", "")}</td></tr>
        <tr><th>Environment</th><td>{self.metadata.get("environment", "")}</td></tr>
        <tr><th>Branch</th><td>{self.metadata.get("branch", "")}</td></tr>
        <tr><th>Commit</th><td>{self.metadata.get("commit", "")}</td></tr>
        <tr><th>Generated At</th><td>{self.metadata.get("generated_at", "")}</td></tr>
        <tr><th>Python version</th><td>{self.metadata.get("python_version", "")}</td></tr>
    </table>
</div>
    <div id="fullscreen-overlay" class="fullscreen-overlay" onclick="closeFullscreen()"></div>
    <div class="checkbox-container">
      <label>
        <input type="checkbox" id="failedOnlyCheckbox" />
        Failed only (<span>{self.filters.get("failed", 0)}</span>)
      </label>
      <label>
        <input type="checkbox" id="errorOnlyCheckbox" />
        Errors only (<span>{self.filters.get("error", 0)}</span>)
      </label>
      <label>
        <input type="checkbox" id="skippedOnlyCheckbox" />
        Skipped only (<span>{self.filters.get("skipped", 0)}</span>)
      </label>
      <label style="margin-left: 1rem;">
        <input type="checkbox" id="untrackedOnlyCheckbox" />
        Without links (<span>{self.filters.get("untracked", 0)}</span>)
      </label>
      <span onclick="toggleUntrackedInfo()" style="
  display: inline-flex;
  justify-content: center;
  align-items: center;
  width: 18px;
  height: 18px;
  margin-left: 6px;
  background-color: var(--blue-bg, #3498db);
  color: var(--blue-fg, #09253c);
  border-radius: 50%;
  font-size: 12px;
  font-weight: bold;
  cursor: pointer;
  user-select: none;
" title="What does without links mean?">i</span>

<div id="untrackedInfoCard" style="
  display: none;
  background: var(--panel, #f9f9f9);
  color: var(--ink, #333);
  border: 1px solid var(--edge, #ccc);
  border-radius: 6px;
  padding: 10px 14px;
  margin-top: 8px;
  max-width: 400px;
  font-size: 0.85em;
  box-shadow: 0 2px 10px rgba(0,0,0,0.1);
">
  <strong>Tests without links:</strong><br>
  These tests do not have any associated tracking markers like:
  <ul style="margin: 6px 0 0 16px; padding: 0;">
    <li><code>pytest.mark.link("https://...")</code></li>
    <li><code>pytest.mark.jira("PROJ-123")</code></li>
    <li><code>pytest.mark.issue("https://...")</code></li>
    <li><code>pytest.mark.testcase("https://...")</code></li>
  </ul>
  Add these markers to your test to track them better
</div>
<label style="margin-left: 1rem;">
  <input type="checkbox" id="flakyOnlyCheckbox">
  Flaky only (<span>{self.filters.get("flaky", 0)}</span>)
</label>
    </div>
    <div class="search-container">
          <input
  type="text"
  id="universal-search"
  placeholder="🔍 Search by test names, link IDs, or error logs..."
  style="width: 100%; padding: 10px; margin-bottom: 20px; font-size: 16px; border-radius: 5px;"
/>
    </div>


    <div id="markersFilter" class="marker-filter" style="margin-bottom: 1rem;">
      <strong>Filter by Markers:</strong><br/>
    """

        # Add checkboxes for all markers
        marker_counts = self.filters.get("marker_counts", {})
        if not marker_counts:
            html += (
                '<span class="muted-hint">'
                "Use <code>pytest.mark.*</code> to enable marker filters"
                "</span>"
            )
        else:
            for marker in sorted(marker_counts):
                count = marker_counts[marker]
                html += (
                    f"<label>"
                    f'<input type="checkbox" value="{marker}" /> '
                    f"{marker} ({count})"
                    f"</label> "
                )

        html += '<div id="tests-container">'

        # Generate test blocks
        for test in self.results:
            status_class = (
                "passed"
                if test["status"] == "passed"
                else (
                    "failed"
                    if test["status"] == "failed"
                    else "error" if test["status"] == "error" else "skipped"
                )
            )
            # NOTE: Parammetrized test name may contains unsupport filesystem-safe chars
            # Use test_name will not match the screenshot.
            # 1. use test["screenshot"] which is the the screenshot path will lost the wild pattern
            # *2. use sanitize_filename which replace non-alphanumeric will match the screenshot filename pattern
            # 3. try to split parametrized will be hard
            screenshot_path = self.find_screenshot_and_copy(
                sanitize_filename(test["test"])
            )
            screenshot_html = (
                f'<div class="details-screenshot"><img src="{screenshot_path}" alt="Screenshot" onclick="toggleFullscreen(this)"></div>'
                if screenshot_path
                else ""
            )
            markers = test.get("markers")
            marker_str = ",".join(markers) if isinstance(markers, list) else ""
            stdout_html = ""
            if test.get("stdout"):
                stdout_escaped = test["stdout"].replace("`", "\\`")  # Escape backticks
                stdout_html = f"""
                <div><strong>STDOUT:</strong> {self.generate_copy_button(stdout_escaped, "stdout")}
                <pre>{test["stdout"]}</pre></div>
                """

            stderr_html = ""
            if test.get("stderr"):
                stderr_escaped = test["stderr"].replace("`", "\\`")
                stderr_html = f"""
                <div><strong>STDERR:</strong> {self.generate_copy_button(stderr_escaped, "stderr")}
                <pre>{test["stderr"]}</pre></div>
                """

            logs_html = ""
            logs_content = test.get("logs")
            if logs_content:
                if isinstance(logs_content, list):
                    logs_display = "\n".join(str(item) for item in logs_content if item)
                else:
                    logs_display = str(logs_content)
                if logs_display.strip():
                    logs_html = f"""
                    <div><strong>Logs:</strong> {self.generate_copy_button(logs_content, "logs")}
                    <pre>{logs_display}</pre></div>
                    """

            trace_html = ""
            error_html = ""

            attempts_html = ""

            if test.get("attempt_count", 0) > 1 and test.get("attempts"):
                attempts_html = (
                    '<div style="margin-top:10px;"><strong>Attempts:</strong>'
                )

                for i, attempt in enumerate(test["attempts"], start=1):
                    status_icon = "✅" if attempt.get("status") == "passed" else "❌"

                    error = attempt.get("error") or ""
                    trace = attempt.get("trace") or ""

                    error_block = (
                        f'<div class="error-content"><strong>Error:</strong> '
                        f"{self.generate_copy_button(error, 'error')}"
                        f"<pre>{error}</pre></div>"
                        if error
                        else ""
                    )

                    trace_block = (
                        f'<div class="trace-content"><strong>Trace:</strong> '
                        f"{self.generate_copy_button(trace, 'trace')}"
                        f"<pre>{trace}</pre></div>"
                        if trace
                        else ""
                    )

                    attempts_html += f"""
                    <details>
                        <summary style="cursor:pointer;">
                            <strong>Attempt {i} {status_icon}</strong>
                        </summary>
                        <div style="margin-top:8px;">
                            {error_block}
                            {trace_block}
                        </div>
                    </details>
                    """

                attempts_html += "</div>"

            search_error = ""

            if test.get("error"):
                full_error = test["error"]
                full_trace = test["trace"]
                trace_content = extract_trace_block(full_trace)
                error_content = extract_error_block(full_error)

                if trace_content and trace_content.strip():
                    trace_html = f"""
                    <div class="trace-content"><strong>Trace:</strong> {self.generate_copy_button(trace_content, "trace")}
                    <pre>{trace_content}</pre></div>
                    """

                if error_content and error_content.strip():
                    error_html = f"""
                    <div class="error-content"><strong>Error:</strong> {self.generate_copy_button(error_content, "error")}
                    <pre>{error_content}</pre></div>
                    """
                    search_error = (
                        error_content.replace("\n", " ").replace("\r", " ")
                    )[:1000]

            flaky_badge = ""
            if test.get("flaky"):
                attempt_count = test.get("attempt_count", 1)

                label = "FLAKY"
                if attempt_count > 1:
                    label = f"FLAKY ({attempt_count} attempts)"

                flaky_badge = f'<span class="is-flaky">{label}</span>'
            else:
                # Invisible placeholder to preserve layout
                flaky_badge = (
                    '<span style="display:inline-block; min-width:40px;"></span>'
                )

            link_html = ""
            links = test.get("links", [])
            if links:
                for url in links:
                    link_html += f'<a class="test-tracking-link" href="{url}" target="_blank"> Link </a>'
            else:
                # Invisible placeholder to preserve layout
                link_html = (
                    '<span style="display:inline-block; min-width:45px;"></span>'
                )

            similar_badge = ""
            group_id = test.get("similar_error_group")
            group = self.similar_error_groups.get(group_id)
            if group and len(group["nodeids"]) > 1:
                similar_count = len(group["nodeids"]) - 1
                similar_badge = (
                    f'<button class="similar-errors-badge" data-group="{escape(group_id, quote=True)}" '
                    f'aria-haspopup="dialog" aria-expanded="false" '
                    f'title="{similar_count} tests with similar failure messages" '
                    f'aria-label="Show {similar_count} tests with similar failure messages" '
                    f'aria-controls="similar-errors-popover">'
                    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" '
                    'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                    'stroke-linejoin="round" aria-hidden="true" focusable="false">'
                    '<path d="m12 3 10 5-10 5L2 8Z"></path>'
                    '<path d="m2 12 10 5 10-5"></path></svg>'
                    f"<span>{similar_count}</span></button>"
                )
            escaped_test_name = escape(test["test"])
            test_anchor = stable_test_anchor(test["nodeid"])
            html += f"""    
<div id="{test_anchor}" class="test test-card" data-nodeid="{escape(test["nodeid"], quote=True)}" tabindex="-1" data-name="{escaped_test_name}" data-link="{",".join(test.get("links") or [])}" data-markers="{marker_str}" data-error="{escape(search_error)}">
  <div class="header {status_class}" onclick="toggleDetails(this)">
    <div class="header-section test-info">
      <span class="toggle"></span>
      <strong>{escaped_test_name}</strong>
      <span>— {test["status"].upper()}</span>
    </div>
    <div class="header-section meta">
      <span class="nodeid-badge">
        <code>{escape(test["nodeid"], quote=True)}</code>
          {self.generate_copy_button(test["nodeid"], "nodeid")}
          <button class="inline-copy-btn test-link-btn" onclick="event.stopPropagation(); copyTestLink('{test_anchor}', this)" title="Copy link to test">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"></path>
              <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"></path>
            </svg>
          </button>
      </span>
      <span class="worker-id">{test["worker"]}</span>{similar_badge}
    </div>

    <div class="header-section badges-and-timing">
      {flaky_badge}
      {link_html}
      <span class="timestamp">⏱ {test.get("duration", 0):.2f}s</span>
    </div>
  </div>

  <div class="details">
    <div class="details-content">
      <div class="details-text">
    {error_html}
    {trace_html}
    {stdout_html}
    {stderr_html}
    {logs_html}
    {attempts_html}
      </div>
      {screenshot_html}
    </div>
  </div>
</div>

    """

        # Add summary
        total_tests = len(self.results)
        failed_tests = sum(1 for t in self.results if t["status"] == "failed")
        error_tests = sum(1 for t in self.results if t["status"] == "error")
        slowest_test = max(
            self.results, key=lambda x: x.get("duration", 0), default=None
        )
        slowest_test_name = slowest_test["test"] if slowest_test else "N/A"
        slowest_test_duration = slowest_test.get("duration", 0) if slowest_test else 0

        summary_html = f"""
            <div class="report-summary {"success" if failed_tests == 0 and error_tests == 0 else "failure"}">
              {
            "<strong>Bingo!</strong> All your tests passed!"
            if failed_tests == 0 and error_tests == 0
            else (
                f"Total tests: {total_tests}, "
                f"Failures: {failed_tests}, "
                f"Errors: {error_tests}."
            )
        }
              The slowest test was <strong>{
            escape(slowest_test_name, quote=True)
        }</strong> at {slowest_test_duration:.2f}s.
            </div>
            """

        html = html.replace(
            '<div id="tests-container">', summary_html + '<div id="tests-container">'
        )
        if self.similar_error_groups:
            from pytest_html_plus.similar_errors_ui import render_similar_errors

            html += render_similar_errors(
                self.similar_error_groups, self.results, stable_test_anchor
            )
        html += """
    </div></div>
    <footer class="report-footer">
      Built by <a href="https://github.com/reporterplus" target="_blank" rel="noopener noreferrer">reporterplus</a>
    </footer>
    </body></html>
    """

        # Save report
        os.makedirs(self.output_dir, exist_ok=True)
        output_file = os.path.join(self.output_dir, "report.html")
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html)


if __name__ == "__main__":
    main()
