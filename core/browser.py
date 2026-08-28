import os
from pathlib import Path
from playwright.sync_api import sync_playwright


class BrowserManager:
    def __init__(self, app_dir: Path):
        self.app_dir = app_dir
        self.profiles = app_dir / "profiles"
        self.profiles.mkdir(parents=True, exist_ok=True)
        self.pw = None
        self.contexts = {}

    def _ensure_pw(self):
        if self.pw is None:
            self.pw = sync_playwright().start()

    def open_persistent(self, browser_type, profile_id, url):
        self._ensure_pw()
        profile = self.profiles / profile_id
        profile.mkdir(parents=True, exist_ok=True)

        if browser_type == "firefox":
            context = self.pw.firefox.launch_persistent_context(
                user_data_dir=str(profile),
                headless=False,
            )
        else:
            context = self.pw.chromium.launch_persistent_context(
                user_data_dir=str(profile),
                headless=False,
                channel="chrome" if os.name == "nt" else None,
            )

        self.contexts[profile_id] = context
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(url, wait_until="domcontentloaded")
        return context, page

    def new_context(self, browser_type, profile_id):
        self._ensure_pw()
        profile = self.profiles / profile_id
        if browser_type == "firefox":
            return self.pw.firefox.launch_persistent_context(
                user_data_dir=str(profile), headless=False
            )
        return self.pw.chromium.launch_persistent_context(
            user_data_dir=str(profile), headless=False, channel="chrome"
        )

    def close(self):
        for ctx in list(self.contexts.values()):
            try:
                ctx.close()
            except Exception:
                pass
        self.contexts.clear()
        if self.pw:
            self.pw.stop()
            self.pw = None
