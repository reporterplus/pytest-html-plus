import hashlib
import os
import uuid

SCREENSHOT_PREFIX = "pytest-html-plus-"


def resolve_driver(item):
    candidates = getattr(item, "funcargs", {})

    # 1. Priority: 'page'
    page = candidates.get("page")
    if page and hasattr(page, "screenshot"):
        return page

    # 2. .screenshot() fallback
    for val in candidates.values():
        if hasattr(val, "screenshot"):
            return val

    # 3. Selenium fallback
    for val in candidates.values():
        if hasattr(val, "get_screenshot_as_file"):
            return val

    # 4. Manual override
    if hasattr(item, "page_for_screenshot"):
        print("[resolve_driver] Using manually attached screenshot object")
        return item.page_for_screenshot

    return None


def sanitize_filename(name):
    return "".join(c if c.isalnum() else "_" for c in name)


def screenshot_filename(nodeid):
    """A bounded, filesystem-safe name unique to the full pytest node ID."""
    digest = hashlib.sha256(nodeid.encode("utf-8")).hexdigest()
    return f"{SCREENSHOT_PREFIX}{digest}_failure.png"


def _remove_file_quietly(filepath):
    try:
        os.unlink(filepath)
    except OSError:
        # Cleanup is best-effort and must not mask the original capture error.
        pass


def take_screenshot_generic(path, item, driver):
    os.makedirs(path, exist_ok=True)
    filename = os.path.join(path, screenshot_filename(item.nodeid))
    temp_filename = os.path.join(path, f".tmp-{uuid.uuid4().hex}.png")
    promoted = False

    try:
        if hasattr(driver, "screenshot"):
            result = driver.screenshot(path=temp_filename)
        elif hasattr(driver, "save_screenshot"):
            result = driver.save_screenshot(temp_filename)
        elif hasattr(driver, "get_screenshot_as_file"):
            result = driver.get_screenshot_as_file(temp_filename)
        else:
            raise RuntimeError(f"No screenshot method found for: {type(driver)}")

        if (
            result is False
            or not os.path.isfile(temp_filename)
            or os.path.getsize(temp_filename) == 0
        ):
            return None

        os.replace(temp_filename, filename)
        promoted = True
        return filename
    finally:
        if not promoted:
            _remove_file_quietly(temp_filename)
