import re
import time
from pathlib import Path


class AutomationEngine:
    """
    Browser workflow.

    This engine intentionally does not rotate accounts to evade quotas/rate limits.
    It can use one selected persistent browser profile and stops on a service-level
    limitation. A future compliant account-selection policy can be plugged in here.
    """

    def __init__(self, browser_manager, credentials):
        self.browser_manager = browser_manager
        self.credentials = credentials
        self.stop_requested = False

    def run(self, settings, log, should_stop):
        account = settings["account"]
        browser_type = settings["browser"]

        context = self.browser_manager.new_context(browser_type, account.id)
        target = context.pages[0] if context.pages else context.new_page()
        deepseek = context.new_page()

        try:
            log(f"Opening target: {settings_url(settings)}")
            target.goto(settings_url(settings), wait_until="domcontentloaded")

            deepseek.goto("https://chat.deepseek.com/", wait_until="domcontentloaded")
            log("DeepSeek opened. If this profile is not logged in, log in manually.")

            item_no = 0
            while not should_stop():
                item_no += 1
                log(f"Processing item {item_no}")

                screenshot = self._capture(target, item_no)
                log(f"Screenshot: {screenshot}")

                deepseek.bring_to_front()
                result = self._ask_deepseek(deepseek, screenshot, settings, log)

                if result is None:
                    log("No numeric answer detected. Stopping for safety.")
                    break

                log(f"DeepSeek answer: {result}")

                target.bring_to_front()
                self._click_option(target, result, settings["option_selector"], log)
                self._wait_timer(target, settings["timer_selector"], log)

                if not settings.get("continuous", False):
                    log("Continuous mode is disabled. Finished one item.")
                    break

                self._click_next(target, settings["next_selector"], log)

        finally:
            try:
                context.close()
            except Exception:
                pass

    def _capture(self, page, item_no):
        out = Path.home() / "DeepSeekBrowserAutomation" / "screenshots"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"item_{item_no:05d}.png"
        page.screenshot(path=str(path), full_page=True)
        return str(path)

    def _ask_deepseek(self, page, screenshot, settings, log):
        # Upload through the configured file input if available.
        input_selector = settings.get("input_selector", "")
        if input_selector:
            try:
                page.locator(input_selector).set_input_files(screenshot)
            except Exception as e:
                log(f"Image input selector failed: {e}")

        # Fill prompt into a textarea/contenteditable if discoverable.
        prompt = settings.get("prompt", "")
        filled = False
        for selector in ["textarea", '[contenteditable="true"]', 'textarea[placeholder*="Message"]']:
            try:
                loc = page.locator(selector).first
                if loc.is_visible(timeout=1000):
                    loc.fill(prompt)
                    filled = True
                    break
            except Exception:
                pass

        if not filled:
            log("Could not find DeepSeek prompt input. Configure the input UI/selector.")
            return None

        send_selector = settings.get("send_selector", "")
        if send_selector:
            try:
                page.locator(send_selector).click()
            except Exception:
                page.keyboard.press("Enter")
        else:
            page.keyboard.press("Enter")

        # Wait for a response selector to contain text.
        response_selector = settings.get("response_selector", "")
        deadline = time.time() + 120
        last_text = ""
        while time.time() < deadline:
            if self.stop_requested:
                return None
            try:
                texts = page.locator(response_selector).all_inner_texts()
                if texts:
                    candidate = texts[-1].strip()
                    if candidate and candidate != last_text:
                        last_text = candidate
                        number = self._extract_number(candidate)
                        if number is not None:
                            return number
            except Exception:
                pass
            time.sleep(1)

        log("Timed out waiting for DeepSeek response.")
        return None

    @staticmethod
    def _extract_number(text):
        # Only accept a standalone small integer, avoiding accidental extraction
        # from long prose.
        m = re.search(r"(?<!\d)([1-9]\d?)(?!\d)", text.strip())
        return int(m.group(1)) if m else None

    def _click_option(self, page, option_number, selector, log):
        loc = page.locator(selector)
        count = loc.count()
        if count == 0:
            raise RuntimeError(f"No option elements found for selector: {selector}")
        if option_number < 1 or option_number > count:
            raise RuntimeError(f"Option {option_number} is outside 1..{count}")
        loc.nth(option_number - 1).click()
        log(f"Clicked option {option_number}")

    def _wait_timer(self, page, selector, log):
        if not selector:
            return

        log("Waiting for timer...")
        deadline = time.time() + 3600
        previous = None
        while time.time() < deadline:
            if self.stop_requested:
                return

            try:
                text = page.locator(selector).inner_text(timeout=1000).strip()
            except Exception:
                # If timer disappeared, assume it has completed.
                log("Timer element disappeared; continuing.")
                return

            if text != previous:
                previous = text
                log(f"Timer: {text}")

            # Generic completion checks. Customize if the target uses a special format.
            normalized = text.lower()
            if normalized in {"0", "00:00", "00:00:00", "done", "finished"}:
                return

            m = re.search(r"(?:(\d+):)?(\d+):(\d+)$", text)
            if m:
                h = int(m.group(1) or 0)
                mm = int(m.group(2))
                ss = int(m.group(3))
                if h == 0 and mm == 0 and ss == 0:
                    return

            time.sleep(0.5)

    def _click_next(self, page, selector, log):
        if not selector:
            raise RuntimeError("Next-item selector is empty.")
        page.locator(selector).click()
        log("Moved to next item.")


def settings_url(settings):
    # Kept separate to make it easy to add authentication/session navigation later.
    return settings.get("target_url", "https://example.com")
