import sys
import json
import re
import time
import logging
from pathlib import Path

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QFormLayout, QLineEdit, QSpinBox, QComboBox, QPushButton,
    QListWidget, QLabel, QCheckBox, QMessageBox, QPlainTextEdit,
    QTabWidget, QGroupBox
)

from core.config import AppConfig, AccountConfig
from core.security import CredentialStore
from core.browser import BrowserManager
from core.automation import AutomationEngine


APP_DIR = Path.home() / "DeepSeekBrowserAutomation"
APP_DIR.mkdir(exist_ok=True)
(APP_DIR / "profiles").mkdir(exist_ok=True)
(APP_DIR / "screenshots").mkdir(exist_ok=True)
(APP_DIR / "logs").mkdir(exist_ok=True)

logging.basicConfig(
    filename=APP_DIR / "logs" / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


class Worker(QThread):
    log = Signal(str)
    finished_ok = Signal()
    failed = Signal(str)

    def __init__(self, engine, settings):
        super().__init__()
        self.engine = engine
        self.settings = settings
        self._stop = False

    def stop(self):
        self._stop = True
        self.engine.stop_requested = True

    def run(self):
        try:
            self.engine.run(self.settings, self.log.emit, lambda: self._stop)
            self.finished_ok.emit()
        except Exception as e:
            logging.exception("Worker failed")
            self.failed.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("DeepSeek Browser Automation")
        self.resize(1000, 720)

        self.config = AppConfig.load()
        self.credentials = CredentialStore()
        self.browser = BrowserManager(APP_DIR)
        self.worker = None

        tabs = QTabWidget()
        tabs.addTab(self._accounts_tab(), "Accounts")
        tabs.addTab(self._target_tab(), "Target")
        tabs.addTab(self._deepseek_tab(), "DeepSeek")
        tabs.addTab(self._run_tab(), "Run")
        self.setCentralWidget(tabs)

    def _accounts_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        group = QGroupBox("DeepSeek browser profiles (max 4)")
        gl = QVBoxLayout(group)
        self.account_list = QListWidget()
        self.account_list.currentRowChanged.connect(self._load_account)
        gl.addWidget(self.account_list)

        form = QFormLayout()
        self.email = QLineEdit()
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        self.account_name = QLineEdit()
        form.addRow("Name", self.account_name)
        form.addRow("Email", self.email)
        form.addRow("Password", self.password)
        gl.addLayout(form)

        buttons = QHBoxLayout()
        for text, slot in [
            ("New", self._new_account),
            ("Save", self._save_account),
            ("Delete", self._delete_account),
            ("Open Login", self._open_login),
        ]:
            b = QPushButton(text)
            b.clicked.connect(slot)
            buttons.addWidget(b)
        gl.addLayout(buttons)
        layout.addWidget(group)

        self._refresh_accounts()
        return w

    def _target_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        self.target_url = QLineEdit(self.config.target_url)
        self.option_selector = QLineEdit(self.config.option_selector)
        self.timer_selector = QLineEdit(self.config.timer_selector)
        self.next_selector = QLineEdit(self.config.next_selector)
        self.item_selector = QLineEdit(self.config.item_selector)
        self.full_page = QCheckBox()
        self.full_page.setChecked(self.config.full_page)

        form.addRow("Target URL", self.target_url)
        form.addRow("Option selector", self.option_selector)
        form.addRow("Timer selector", self.timer_selector)
        form.addRow("Next-item selector", self.next_selector)
        form.addRow("Item selector (optional)", self.item_selector)
        form.addRow("Full-page screenshot", self.full_page)

        save = QPushButton("Save Target Settings")
        save.clicked.connect(self._save_settings)
        form.addRow(save)
        return w

    def _deepseek_tab(self):
        w = QWidget()
        form = QFormLayout(w)
        self.deepseek_url = QLineEdit(self.config.deepseek_url)
        self.prompt = QPlainTextEdit(self.config.prompt)
        self.response_selector = QLineEdit(self.config.response_selector)
        self.input_selector = QLineEdit(self.config.input_selector)
        self.send_selector = QLineEdit(self.config.send_selector)

        form.addRow("DeepSeek URL", self.deepseek_url)
        form.addRow("Prompt", self.prompt)
        form.addRow("Image/file input selector", self.input_selector)
        form.addRow("Send button selector", self.send_selector)
        form.addRow("Response selector", self.response_selector)

        save = QPushButton("Save DeepSeek Settings")
        save.clicked.connect(self._save_settings)
        form.addRow(save)
        return w

    def _run_tab(self):
        w = QWidget()
        layout = QVBoxLayout(w)

        row = QHBoxLayout()
        row.addWidget(QLabel("Browser"))
        self.browser_type = QComboBox()
        self.browser_type.addItems(["chromium", "firefox"])
        self.browser_type.setCurrentText(self.config.browser)
        row.addWidget(self.browser_type)

        row.addWidget(QLabel("Account"))
        self.run_account = QComboBox()
        self._refresh_run_accounts()
        row.addWidget(self.run_account)

        self.continuous = QCheckBox("Continuous")
        self.continuous.setChecked(self.config.continuous)
        row.addWidget(self.continuous)
        layout.addLayout(row)

        btns = QHBoxLayout()
        start = QPushButton("Start")
        start.clicked.connect(self._start)
        stop = QPushButton("Stop")
        stop.clicked.connect(self._stop)
        btns.addWidget(start)
        btns.addWidget(stop)
        layout.addLayout(btns)

        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        layout.addWidget(self.log)

        return w

    def _refresh_accounts(self):
        self.account_list.clear()
        for a in self.config.accounts:
            self.account_list.addItem(f"{a.name} — {a.email}")

    def _refresh_run_accounts(self):
        self.run_account.clear()
        for i, a in enumerate(self.config.accounts):
            self.run_account.addItem(f"{i+1}: {a.name}")

    def _load_account(self, row):
        if row < 0 or row >= len(self.config.accounts):
            return
        a = self.config.accounts[row]
        self.account_name.setText(a.name)
        self.email.setText(a.email)
        self.password.setText(self.credentials.get(a.id) or "")

    def _new_account(self):
        if len(self.config.accounts) >= 4:
            QMessageBox.warning(self, "Limit", "Maximum 4 profiles.")
            return
        import uuid
        a = AccountConfig(id=str(uuid.uuid4()), name=f"Account {len(self.config.accounts)+1}", email="")
        self.config.accounts.append(a)
        self.config.save()
        self._refresh_accounts()
        self.account_list.setCurrentRow(len(self.config.accounts)-1)
        self._refresh_run_accounts()

    def _save_account(self):
        row = self.account_list.currentRow()
        if row < 0:
            self._new_account()
            row = self.account_list.currentRow()
        if row < 0:
            return
        a = self.config.accounts[row]
        a.name = self.account_name.text().strip() or f"Account {row+1}"
        a.email = self.email.text().strip()
        self.credentials.set(a.id, self.password.text())
        self.config.save()
        self._refresh_accounts()
        self._refresh_run_accounts()
        self.account_list.setCurrentRow(row)

    def _delete_account(self):
        row = self.account_list.currentRow()
        if row < 0:
            return
        a = self.config.accounts.pop(row)
        self.credentials.delete(a.id)
        self.config.save()
        self._refresh_accounts()
        self._refresh_run_accounts()

    def _open_login(self):
        row = self.account_list.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Account", "Select an account first.")
            return
        a = self.config.accounts[row]
        self.browser.open_persistent(self.browser_type.currentText(), a.id, self.deepseek_url.text())

    def _save_settings(self):
        self.config.target_url = self.target_url.text().strip()
        self.config.option_selector = self.option_selector.text().strip()
        self.config.timer_selector = self.timer_selector.text().strip()
        self.config.next_selector = self.next_selector.text().strip()
        self.config.item_selector = self.item_selector.text().strip()
        self.config.full_page = self.full_page.isChecked()
        self.config.deepseek_url = self.deepseek_url.text().strip()
        self.config.prompt = self.prompt.toPlainText()
        self.config.input_selector = self.input_selector.text().strip()
        self.config.send_selector = self.send_selector.text().strip()
        self.config.response_selector = self.response_selector.text().strip()
        self.config.browser = self.browser_type.currentText()
        self.config.continuous = self.continuous.isChecked() if hasattr(self, "continuous") else False
        self.config.save()
        QMessageBox.information(self, "Saved", "Settings saved.")

    def _start(self):
        self._save_settings()
        if not self.config.accounts:
            QMessageBox.warning(self, "Account", "Add a DeepSeek profile first.")
            return
        idx = self.run_account.currentIndex()
        engine = AutomationEngine(self.browser, self.credentials)
        self.worker = Worker(engine, {
            "account": self.config.accounts[idx],
            "browser": self.browser_type.currentText(),
            "continuous": self.continuous.isChecked(),
        })
        self.worker.log.connect(self._log)
        self.worker.failed.connect(lambda e: self._log("ERROR: " + e))
        self.worker.start()
        self._log("Started.")

    def _stop(self):
        if self.worker:
            self.worker.stop()
            self._log("Stop requested.")

    def _log(self, text):
        self.log.appendPlainText(text)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())
