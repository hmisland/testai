import json
from dataclasses import dataclass, asdict, field
from pathlib import Path

CONFIG_PATH = Path.home() / "DeepSeekBrowserAutomation" / "config.json"


@dataclass
class AccountConfig:
    id: str
    name: str
    email: str


@dataclass
class AppConfig:
    target_url: str = "https://example.com"
    deepseek_url: str = "https://chat.deepseek.com/"
    browser: str = "chromium"

    option_selector: str = "button.option"
    timer_selector: str = "#timer"
    next_selector: str = "button.next"
    item_selector: str = ""

    input_selector: str = 'input[type="file"]'
    send_selector: str = ""
    response_selector: str = "div.markdown"

    prompt: str = (
        "Analyze the attached screenshot. Return ONLY the number of the correct "
        "option, for example: 3. Do not add any explanation."
    )

    full_page: bool = True
    continuous: bool = False
    accounts: list[AccountConfig] = field(default_factory=list)

    @classmethod
    def load(cls):
        if not CONFIG_PATH.exists():
            return cls()
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            accounts = [AccountConfig(**x) for x in data.pop("accounts", [])]
            obj = cls(**data)
            obj.accounts = accounts
            return obj
        except Exception:
            return cls()

    def save(self):
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        data = asdict(self)
        CONFIG_PATH.write_text(
            json.dumps(data, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
