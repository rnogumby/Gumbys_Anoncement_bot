import asyncio
import logging
import os
import re
import sys
import threading

import aiohttp
from dotenv import dotenv_values
from PySide6 import QtCore, QtGui, QtWidgets

import bot


APP_TITLE = "Gumbys Announcement Bot"
WINDOWS_FONT_PATHS = (
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
)


class GuiLogSignals(QtCore.QObject):
    message = QtCore.Signal(str)


class GuiLogHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.signals = GuiLogSignals()
        self.setFormatter(
            logging.Formatter(
                "%(asctime)s %(levelname)s %(message)s",
                datefmt="%H:%M:%S",
            )
        )

    def emit(self, record: logging.LogRecord) -> None:
        self.signals.message.emit(self.format(record))


class BotWorker(QtCore.QThread):
    error = QtCore.Signal(str)

    def __init__(self, stop_event: threading.Event) -> None:
        super().__init__()
        self.stop_event = stop_event

    def run(self) -> None:
        try:
            asyncio.run(bot.main(self.stop_event))
        except Exception as error:
            bot.logger.exception("Bot worker failed")
            self.error.emit(str(error))


class TestWorker(QtCore.QThread):
    result = QtCore.Signal(bool)

    def run(self) -> None:
        async def send_test() -> bool:
            if not bot.LIVE_WEBHOOK_URL:
                bot.logger.warning(
                    "LIVE_WEBHOOK_URL is missing; test notification skipped"
                )
                return False

            embed = {
                "title": "Gumbys Announcement Bot test",
                "description": "The dashboard is connected to your live webhook.",
                "color": 0x45E8FF,
                "footer": {"text": "GUI test notification"},
            }
            async with aiohttp.ClientSession(
                headers=bot.DEFAULT_HEADERS
            ) as session:
                return await bot.send_notification(
                    session,
                    bot.LIVE_WEBHOOK_URL,
                    embed,
                )

        try:
            self.result.emit(asyncio.run(send_test()))
        except Exception:
            bot.logger.exception("Test notification failed")
            self.result.emit(False)


def add_shadow(widget: QtWidgets.QWidget, color: QtGui.QColor) -> None:
    shadow = QtWidgets.QGraphicsDropShadowEffect(widget)
    shadow.setBlurRadius(38)
    shadow.setOffset(0, 10)
    shadow.setColor(color)
    widget.setGraphicsEffect(shadow)


def load_application_font(app: QtWidgets.QApplication) -> None:
    if sys.platform.startswith("win"):
        for font_path in WINDOWS_FONT_PATHS:
            if not os.path.exists(font_path):
                continue
            font_id = QtGui.QFontDatabase.addApplicationFont(font_path)
            families = QtGui.QFontDatabase.applicationFontFamilies(font_id)
            if families:
                app.setFont(QtGui.QFont(families[0], 10))
                return

    app.setFont(
        QtGui.QFontDatabase.systemFont(
            QtGui.QFontDatabase.SystemFont.GeneralFont
        )
    )


def channel_detail(count: int) -> str:
    label = "CHANNEL" if count == 1 else "CHANNELS"
    return f"{count} {label}"


class PlatformCard(QtWidgets.QFrame):
    def __init__(
        self,
        platform: str,
        detail: str,
        accent: str,
        status: str,
    ) -> None:
        super().__init__()
        self.setObjectName("platformCard")
        self.setStyleSheet(
            f"""
            QFrame#platformCard {{
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #19131f,
                    stop:1 #0d0a12
                );
                border: 2px solid {accent};
                border-radius: 18px;
            }}
            QLabel {{
                background: transparent;
                border: none;
            }}
            """
        )

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(5)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        orb = QtWidgets.QLabel()
        orb.setFixedSize(18, 18)
        orb.setStyleSheet(
            f"""
            background: {accent};
            border-radius: 9px;
            border: none;
            """
        )
        add_shadow(orb, QtGui.QColor(accent))

        platform_label = QtWidgets.QLabel(platform.upper())
        platform_label.setStyleSheet(
            "color: #b6aabc; font-size: 12px; letter-spacing: 3px;"
        )
        top_row.addWidget(orb)
        top_row.addSpacing(12)
        top_row.addWidget(platform_label)
        top_row.addStretch()

        detail_label = QtWidgets.QLabel(detail)
        detail_label.setStyleSheet(
            "color: #f7effd; font-size: 22px; font-weight: 700;"
        )

        status_label = QtWidgets.QLabel(status.upper())
        status_label.setStyleSheet(
            "color: #8c8293; font-size: 10px; letter-spacing: 2px;"
        )

        layout.addLayout(top_row)
        layout.addWidget(detail_label)
        layout.addStretch()
        layout.addWidget(status_label)

        add_shadow(self, QtGui.QColor(accent).lighter(120))
        self.detail_label = detail_label
        self.status_label = status_label

    def update_values(self, detail: str, status: str) -> None:
        self.detail_label.setText(detail)
        self.status_label.setText(status.upper())


ENV_KEYS = (
    "LIVE_WEBHOOK_URL",
    "VIDEO_WEBHOOK_URL",
    "TWITCH_CLIENT_ID",
    "TWITCH_CLIENT_SECRET",
    "TWITCH_CHANNELS",
    "YOUTUBE_CHANNEL_IDS",
    "KICK_CHANNELS",
    "POLL_SECONDS",
    "LIVE_CONFIRMATION_SECONDS",
    "MENTION_EVERYONE",
    "MENTION_ROLE_ID",
    "STATE_FILE",
)


def env_file_path() -> str:
    return str(bot.application_directory() / ".env")


def read_env_values() -> dict[str, str]:
    path = env_file_path()
    source = path if os.path.exists(path) else str(
        bot.application_directory() / ".env.example"
    )
    values = dotenv_values(source)
    return {
        key: "" if values.get(key) is None else str(values[key])
        for key in ENV_KEYS
    }


def write_env_values(values: dict[str, str]) -> None:
    path = env_file_path()
    existing = ""
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as env_file:
            existing = env_file.read()

    lines = existing.splitlines()
    found: set[str] = set()
    updated_lines: list[str] = []
    for line in lines:
        match = re.match(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", line)
        if match and match.group(1) in values:
            key = match.group(1)
            updated_lines.append(f"{key}={values[key]}")
            found.add(key)
        else:
            updated_lines.append(line)

    for key in ENV_KEYS:
        if key not in found:
            updated_lines.append(f"{key}={values[key]}")

    with open(path, "w", encoding="utf-8", newline="\n") as env_file:
        env_file.write("\n".join(updated_lines).rstrip() + "\n")


class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.resize(760, 720)
        self.setMinimumSize(680, 620)

        values = read_env_values()
        layout = QtWidgets.QVBoxLayout(self)
        tabs = QtWidgets.QTabWidget()
        layout.addWidget(tabs)

        discord_tab = QtWidgets.QWidget()
        discord_layout = QtWidgets.QFormLayout(discord_tab)
        discord_layout.setContentsMargins(24, 24, 24, 24)
        discord_layout.setSpacing(14)
        self.live_webhook = QtWidgets.QLineEdit(values["LIVE_WEBHOOK_URL"])
        self.video_webhook = QtWidgets.QLineEdit(values["VIDEO_WEBHOOK_URL"])
        self.live_webhook.setEchoMode(QtWidgets.QLineEdit.Password)
        self.video_webhook.setEchoMode(QtWidgets.QLineEdit.Password)
        discord_layout.addRow("Live webhook URL", self.live_webhook)
        discord_layout.addRow("Video webhook URL", self.video_webhook)
        tabs.addTab(discord_tab, "Discord")

        platforms_tab = QtWidgets.QWidget()
        platforms_layout = QtWidgets.QFormLayout(platforms_tab)
        platforms_layout.setContentsMargins(24, 24, 24, 24)
        platforms_layout.setSpacing(14)
        self.twitch_client_id = QtWidgets.QLineEdit(values["TWITCH_CLIENT_ID"])
        self.twitch_client_secret = QtWidgets.QLineEdit(
            values["TWITCH_CLIENT_SECRET"]
        )
        self.twitch_client_secret.setEchoMode(QtWidgets.QLineEdit.Password)
        self.twitch_channels = QtWidgets.QLineEdit(values["TWITCH_CHANNELS"])
        self.youtube_channels = QtWidgets.QLineEdit(
            values["YOUTUBE_CHANNEL_IDS"]
        )
        self.kick_channels = QtWidgets.QLineEdit(values["KICK_CHANNELS"])
        platforms_layout.addRow("Twitch client ID", self.twitch_client_id)
        platforms_layout.addRow("Twitch client secret", self.twitch_client_secret)
        platforms_layout.addRow("Twitch channels", self.twitch_channels)
        platforms_layout.addRow("YouTube channel IDs", self.youtube_channels)
        platforms_layout.addRow("Kick channels", self.kick_channels)
        tabs.addTab(platforms_tab, "Platforms")

        general_tab = QtWidgets.QWidget()
        general_layout = QtWidgets.QFormLayout(general_tab)
        general_layout.setContentsMargins(24, 24, 24, 24)
        general_layout.setSpacing(14)
        self.poll_seconds = QtWidgets.QSpinBox()
        self.poll_seconds.setRange(1, 86400)
        self.poll_seconds.setValue(int(values["POLL_SECONDS"] or 60))
        self.confirmation_seconds = QtWidgets.QSpinBox()
        self.confirmation_seconds.setRange(1, 86400)
        self.confirmation_seconds.setValue(
            int(values["LIVE_CONFIRMATION_SECONDS"] or 180)
        )
        self.mention_everyone = QtWidgets.QCheckBox("Mention @everyone")
        self.mention_everyone.setChecked(
            values["MENTION_EVERYONE"].strip().lower()
            in {"1", "true", "yes", "on"}
        )
        self.mention_role_id = QtWidgets.QLineEdit(values["MENTION_ROLE_ID"])
        self.mention_role_id.setValidator(
            QtGui.QRegularExpressionValidator(
                QtCore.QRegularExpression(r"\d*"),
                self,
            )
        )
        self.state_file = QtWidgets.QLineEdit(values["STATE_FILE"] or "notification_state.json")
        general_layout.addRow("Poll seconds", self.poll_seconds)
        general_layout.addRow("Live confirmation seconds", self.confirmation_seconds)
        general_layout.addRow("", self.mention_everyone)
        general_layout.addRow("Mention role ID", self.mention_role_id)
        general_layout.addRow("State file", self.state_file)
        tabs.addTab(general_tab, "General")

        self.show_secrets = QtWidgets.QCheckBox("Show secret values")
        self.show_secrets.toggled.connect(self._set_secret_visibility)
        layout.addWidget(self.show_secrets)

        buttons = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Save
            | QtWidgets.QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _set_secret_visibility(self, visible: bool) -> None:
        echo_mode = (
            QtWidgets.QLineEdit.Normal
            if visible
            else QtWidgets.QLineEdit.Password
        )
        self.live_webhook.setEchoMode(echo_mode)
        self.video_webhook.setEchoMode(echo_mode)
        self.twitch_client_secret.setEchoMode(echo_mode)

    def _save(self) -> None:
        values = {
            "LIVE_WEBHOOK_URL": self.live_webhook.text().strip(),
            "VIDEO_WEBHOOK_URL": self.video_webhook.text().strip(),
            "TWITCH_CLIENT_ID": self.twitch_client_id.text().strip(),
            "TWITCH_CLIENT_SECRET": self.twitch_client_secret.text().strip(),
            "TWITCH_CHANNELS": self.twitch_channels.text().strip(),
            "YOUTUBE_CHANNEL_IDS": self.youtube_channels.text().strip(),
            "KICK_CHANNELS": self.kick_channels.text().strip(),
            "POLL_SECONDS": str(self.poll_seconds.value()),
            "LIVE_CONFIRMATION_SECONDS": str(self.confirmation_seconds.value()),
            "MENTION_EVERYONE": (
                "true" if self.mention_everyone.isChecked() else "false"
            ),
            "MENTION_ROLE_ID": self.mention_role_id.text().strip(),
            "STATE_FILE": self.state_file.text().strip()
            or "notification_state.json",
        }
        try:
            write_env_values(values)
        except OSError as error:
            QtWidgets.QMessageBox.critical(
                self,
                "Unable to save settings",
                str(error),
            )
            return
        self.accept()


class DashboardWindow(QtWidgets.QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.worker: BotWorker | None = None
        self.test_worker: TestWorker | None = None
        self.stop_event = threading.Event()
        self.worker_failed = False
        self.log_handler = GuiLogHandler()

        self._configure_logging()
        self._build_ui()
        self._set_stopped()
        self._start_bot()

    def _configure_logging(self) -> None:
        self.log_handler.signals.message.connect(self._append_log)
        bot.logger.addHandler(self.log_handler)
        bot.logger.setLevel(logging.INFO)

    def _build_ui(self) -> None:
        self.setWindowTitle(APP_TITLE)
        self.resize(1320, 820)
        self.setMinimumSize(1080, 720)

        root = QtWidgets.QWidget()
        root.setObjectName("root")
        root.setStyleSheet(
            """
            QWidget#root {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #05040b,
                    stop:0.48 #10091f,
                    stop:1 #020308
                );
            }
            QLabel {
                background: transparent;
            }
            """
        )
        self.setCentralWidget(root)

        root_layout = QtWidgets.QVBoxLayout(root)
        root_layout.setContentsMargins(48, 38, 48, 38)
        root_layout.setSpacing(0)

        dashboard = QtWidgets.QFrame()
        dashboard.setObjectName("dashboard")
        dashboard.setStyleSheet(
            """
            QFrame#dashboard {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 #201431,
                    stop:0.55 #100c1c,
                    stop:1 #080711
                );
                border: 2px solid #6f4d86;
                border-radius: 26px;
            }
            """
        )
        add_shadow(dashboard, QtGui.QColor(125, 58, 210, 150))

        dashboard_layout = QtWidgets.QVBoxLayout(dashboard)
        dashboard_layout.setContentsMargins(48, 34, 48, 34)
        dashboard_layout.setSpacing(26)

        header = QtWidgets.QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        title_orb = QtWidgets.QLabel()
        title_orb.setFixedSize(16, 16)
        title_orb.setStyleSheet(
            "background: #45f2ff; border-radius: 8px; border: none;"
        )
        add_shadow(title_orb, QtGui.QColor("#45f2ff"))

        title_box = QtWidgets.QVBoxLayout()
        title_box.setContentsMargins(0, 0, 0, 0)
        title_box.setSpacing(3)
        title = QtWidgets.QLabel(APP_TITLE.upper())
        title.setStyleSheet(
            "color: #e9f4ff; font-size: 25px; font-weight: 700;"
            "letter-spacing: 2px;"
        )
        subtitle = QtWidgets.QLabel(
            "LIVE NOTIFICATION CONTROL CONSOLE"
        )
        subtitle.setStyleSheet(
            "color: #758399; font-size: 11px; letter-spacing: 3px;"
        )
        title_box.addWidget(title)
        title_box.addWidget(subtitle)

        header.addWidget(title_orb)
        header.addSpacing(16)
        header.addLayout(title_box)
        header.addStretch()
        dashboard_layout.addLayout(header)

        controls = QtWidgets.QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(18)

        status_card = QtWidgets.QFrame()
        status_card.setObjectName("statusCard")
        status_card.setStyleSheet(
            """
            QFrame#statusCard {
                background: #090912;
                border: 2px solid #4e2f65;
                border-radius: 18px;
            }
            QLabel { background: transparent; border: none; }
            """
        )
        status_layout = QtWidgets.QHBoxLayout(status_card)
        status_layout.setContentsMargins(24, 18, 24, 18)
        status_layout.setSpacing(16)

        self.status_orb = QtWidgets.QLabel()
        self.status_orb.setFixedSize(18, 18)
        status_layout.addWidget(self.status_orb)

        status_texts = QtWidgets.QVBoxLayout()
        status_texts.setContentsMargins(0, 0, 0, 0)
        status_texts.setSpacing(4)
        status_caption = QtWidgets.QLabel("SYSTEM STATUS")
        status_caption.setStyleSheet(
            "color: #718b9d; font-size: 10px; letter-spacing: 3px;"
        )
        self.status_label = QtWidgets.QLabel("STOPPED")
        self.status_label.setStyleSheet(
            "color: #dffcff; font-size: 21px; font-weight: 700;"
            "letter-spacing: 2px;"
        )
        status_texts.addWidget(status_caption)
        status_texts.addWidget(self.status_label)
        status_layout.addLayout(status_texts)
        status_layout.addStretch()
        add_shadow(status_card, QtGui.QColor(85, 61, 116, 150))

        button_column = QtWidgets.QHBoxLayout()
        button_column.setContentsMargins(0, 0, 0, 0)
        button_column.setSpacing(14)

        self.start_button = QtWidgets.QPushButton("START")
        self.stop_button = QtWidgets.QPushButton("STOP")
        self.test_button = QtWidgets.QPushButton("TEST")
        self.settings_button = QtWidgets.QPushButton("SETTINGS")
        for button in (
            self.start_button,
            self.stop_button,
            self.test_button,
            self.settings_button,
        ):
            button.setMinimumHeight(54)
            button.setCursor(QtCore.Qt.PointingHandCursor)

        self.start_button.setObjectName("startButton")
        self.stop_button.setObjectName("darkButton")
        self.test_button.setObjectName("darkButton")
        self.settings_button.setObjectName("darkButton")
        button_style = """
            QPushButton {
                color: #9e91aa;
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #342942,
                    stop:1 #15101e
                );
                border: 1px solid #59376d;
                border-radius: 12px;
                padding: 10px 26px;
                font-size: 14px;
                font-weight: 700;
                letter-spacing: 2px;
            }
            QPushButton:hover {
                border: 1px solid #9b70b8;
                color: #c8bdd1;
            }
            QPushButton:pressed {
                background: #110d18;
            }
            QPushButton:disabled {
                color: #594f60;
                border-color: #32283a;
            }
            QPushButton#startButton {
                color: #02191e;
                background: qlineargradient(
                    x1:0, y1:0, x2:0, y2:1,
                    stop:0 #6df5ff,
                    stop:0.48 #11a9cf,
                    stop:1 #08718c
                );
                border: 1px solid #8ffaff;
            }
            QPushButton#startButton:hover {
                background: #62e9f7;
            }
        """
        self.start_button.setStyleSheet(button_style)
        self.stop_button.setStyleSheet(button_style)
        self.test_button.setStyleSheet(button_style)
        self.settings_button.setStyleSheet(button_style)

        self.start_button.clicked.connect(self._start_bot)
        self.stop_button.clicked.connect(self._stop_bot)
        self.test_button.clicked.connect(self._test_webhook)
        self.settings_button.clicked.connect(self._open_settings)

        button_column.addWidget(self.start_button)
        button_column.addWidget(self.stop_button)
        button_column.addWidget(self.test_button)
        button_column.addWidget(self.settings_button)

        controls.addWidget(status_card, 1)
        controls.addLayout(button_column)
        dashboard_layout.addLayout(controls)

        cards = QtWidgets.QHBoxLayout()
        cards.setContentsMargins(0, 0, 0, 0)
        cards.setSpacing(18)
        self.twitch_card = PlatformCard(
                "Twitch",
                channel_detail(len(bot.TWITCH_CHANNELS)),
                "#9146FF",
                "Live monitor active"
                if bot.TWITCH_CHANNELS
                else "No channels configured",
            )
        self.kick_card = PlatformCard(
                "Kick",
                channel_detail(len(bot.KICK_CHANNELS)),
                "#53FC18",
                "Live monitor active"
                if bot.KICK_CHANNELS
                else "No channels configured",
            )
        self.youtube_card = PlatformCard(
                "YouTube",
                channel_detail(len(bot.YOUTUBE_CHANNEL_IDS)),
                "#FF3D4F",
                "Feed monitor active"
                if bot.YOUTUBE_CHANNEL_IDS
                else "No channels configured",
            )
        cards.addWidget(self.twitch_card)
        cards.addWidget(self.kick_card)
        cards.addWidget(self.youtube_card)
        dashboard_layout.addLayout(cards)

        activity_label = QtWidgets.QLabel("ACTIVITY")
        activity_label.setStyleSheet(
            "color: #70627d; font-size: 10px; letter-spacing: 3px;"
        )
        dashboard_layout.addWidget(activity_label)

        self.log_output = QtWidgets.QPlainTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setMaximumBlockCount(500)
        self.log_output.setStyleSheet(
            """
            QPlainTextEdit {
                color: #88a8b5;
                background: #090912;
                border: 1px solid #3a2947;
                border-radius: 14px;
                padding: 14px;
                font-family: Consolas, monospace;
                font-size: 12px;
            }
            """
        )
        dashboard_layout.addWidget(self.log_output, 1)

        root_layout.addWidget(dashboard)

    def _append_log(self, message: str) -> None:
        self.log_output.appendPlainText(message)

    def _set_running(self) -> None:
        self.status_label.setText("BOT ONLINE")
        self.status_orb.setStyleSheet(
            "background: #45f2ff; border-radius: 9px; border: none;"
        )
        add_shadow(self.status_orb, QtGui.QColor("#45f2ff"))
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)

    def _set_stopping(self) -> None:
        self.status_label.setText("STOPPING")
        self.status_orb.setStyleSheet(
            "background: #f0b35b; border-radius: 9px; border: none;"
        )
        self.stop_button.setEnabled(False)

    def _set_stopped(self) -> None:
        self.status_label.setText("STOPPED")
        self.status_orb.setStyleSheet(
            "background: #6d6475; border-radius: 9px; border: none;"
        )
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def _set_error(self) -> None:
        self.worker_failed = True
        self.status_label.setText("ERROR")
        self.status_orb.setStyleSheet(
            "background: #ff3d4f; border-radius: 9px; border: none;"
        )
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)

    def _start_bot(self) -> None:
        if self.worker is not None and self.worker.isRunning():
            return

        self.stop_event = threading.Event()
        self.worker_failed = False
        self.worker = BotWorker(self.stop_event)
        self.worker.error.connect(self._set_error)
        self.worker.finished.connect(self._bot_finished)
        self.worker.start()
        self._set_running()

    def _stop_bot(self) -> None:
        if self.worker is None or not self.worker.isRunning():
            return
        self.stop_event.set()
        self._set_stopping()

    def _bot_finished(self) -> None:
        self.worker = None
        if self.worker_failed:
            self._set_error()
        else:
            self._set_stopped()

    def _test_webhook(self) -> None:
        if self.test_worker is not None and self.test_worker.isRunning():
            return

        self.test_button.setEnabled(False)
        self.test_worker = TestWorker()
        self.test_worker.result.connect(self._test_finished)
        self.test_worker.start()

    def _test_finished(self, success: bool) -> None:
        self.test_button.setEnabled(True)
        self.test_worker = None
        if success:
            bot.logger.info("Test notification sent")
        else:
            bot.logger.warning("Test notification failed")

    def _open_settings(self) -> None:
        dialog = SettingsDialog(self)
        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return

        try:
            bot.reload_configuration()
        except ValueError as error:
            QtWidgets.QMessageBox.critical(
                self,
                "Unable to apply settings",
                str(error),
            )
            return

        self.twitch_card.update_values(
            channel_detail(len(bot.TWITCH_CHANNELS)),
            "Live monitor active"
            if bot.TWITCH_CHANNELS
            else "No channels configured",
        )
        self.kick_card.update_values(
            channel_detail(len(bot.KICK_CHANNELS)),
            "Live monitor active"
            if bot.KICK_CHANNELS
            else "No channels configured",
        )
        self.youtube_card.update_values(
            channel_detail(len(bot.YOUTUBE_CHANNEL_IDS)),
            "Feed monitor active"
            if bot.YOUTUBE_CHANNEL_IDS
            else "No channels configured",
        )
        bot.logger.info("Settings saved and applied")

    def closeEvent(self, event: QtGui.QCloseEvent) -> None:
        if self.worker is not None and self.worker.isRunning():
            self.stop_event.set()
            self.worker.wait(5000)
        event.accept()


def main() -> int:
    app = QtWidgets.QApplication([])
    app.setStyle("Fusion")
    app.setApplicationName(APP_TITLE)
    load_application_font(app)
    window = DashboardWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
