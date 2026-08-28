# DeepSeek Browser Automation

Windows desktop application for browser-based screenshot analysis.

## Important usage note

This project is intentionally designed **not to bypass DeepSeek usage quotas or rate limits**. It can maintain up to four browser profiles/accounts and can switch profiles when a session is unavailable or the user explicitly selects another profile. It does not automatically rotate accounts because a free quota was exhausted.

The target website and DeepSeek UI selectors are configurable because websites can change their HTML/UI.

## Features

- Windows GUI built with PySide6.
- Chrome/Chromium or Playwright Firefox.
- Up to 4 DeepSeek browser profiles.
- Credentials stored locally using the OS keyring when available.
- Persistent browser profiles, so a user can log in once and reuse the session.
- Capture current page or full scrollable page.
- Configurable target URL.
- Configurable DeepSeek URL and selectors.
- Extract a numeric option from DeepSeek's answer.
- Click a configured option on the target page.
- Wait for a configurable timer before processing the next item.
- Activity log.
- GitHub Actions workflow that builds a Windows EXE.

## Recommended first run

1. Build/run the application.
2. Open Settings.
3. Select Chrome/Chromium.
4. Add one DeepSeek account/profile.
5. Open the DeepSeek profile from the application and log in manually.
6. Configure the target page and selectors.
7. Test one item before enabling continuous processing.

## Build locally

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m playwright install chromium
python app.py
```

## GitHub build

Push the repository to GitHub. The workflow in `.github/workflows/build-windows.yml` builds a Windows artifact named `DeepSeekBrowserAutomation`.

The executable is built with PyInstaller. Playwright browser binaries are included in the artifact so the target Windows PC does not need a separate Playwright installation.

## Selector configuration

The default selectors are deliberately conservative. If the DeepSeek website changes, edit them in Settings rather than changing the Python code.

Example target option selector:

```css
button.option
```

Example timer selector:

```css
#timer
```

Example "next item" selector:

```css
button.next
```

Example DeepSeek response selector:

```css
div.markdown
```

For a real target website, selectors should be determined from that website's HTML.
