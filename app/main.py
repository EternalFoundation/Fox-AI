#!/usr/bin/env python3
"""Raposa IA - mascote de desktop com Gemini."""
import os
import signal
import sys

# No Wayland um app não pode posicionar a própria janela nem ficar por cima;
# pelo XWayland o KDE permite as duas coisas.
if os.environ.get("DISPLAY") and "QT_QPA_PLATFORM" not in os.environ:
    os.environ["QT_QPA_PLATFORM"] = "xcb"
elif os.environ.get("QT_QPA_PLATFORM", "").startswith("wayland") and os.environ.get("DISPLAY"):
    os.environ["QT_QPA_PLATFORM"] = "xcb"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config  # noqa: E402
import sprite  # noqa: E402
from chatmode import ChatWindow  # noqa: E402
from mascot import Mascot  # noqa: E402
from memory import Memory  # noqa: E402
from settings import SettingsWindow  # noqa: E402

from PyQt6.QtCore import Qt, QTimer  # noqa: E402
from PyQt6.QtGui import QIcon, QPainter, QPixmap  # noqa: E402
from PyQt6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

SOCKET = f"raposa-ia-{os.getuid()}"


class Controller:
    def __init__(self, app):
        self.app = app
        self.cfg = config.load()
        self.mem = Memory(self.cfg)
        self.told = False
        self.quitting = False
        app.commitDataRequest.connect(lambda _: setattr(self, "quitting", True))
        ic = self.make_icon()
        app.setWindowIcon(ic)

        self.mascot = Mascot(self)
        self.settings = SettingsWindow(self)
        self.chat = ChatWindow(self)

        self.tray = QSystemTrayIcon(ic)
        self.tray.setToolTip("Raposa IA")
        m = self.menu = QMenu()
        m.addAction("Abrir", self.open_all)
        m.addAction("Modo chat", self.enter_chat_mode)
        m.addAction("Meus chats", self.show_chats)
        m.addAction("Configurações", self.show_settings)
        m.addAction("Esconder", self.hide_all)
        m.addSeparator()
        m.addAction("Sair", self.quit)
        self.tray.setContextMenu(m)
        self.tray.activated.connect(self._tray_clicked)
        self.tray.show()

    def make_icon(self):
        img = sprite.frame("idle", 0.0, mascot=self.cfg["mascot"])
        side = sprite.CW
        sq = QPixmap(side, side)
        sq.fill(Qt.GlobalColor.transparent)
        p = QPainter(sq); p.drawImage(0, 0, img); p.end()
        return QIcon(sq.scaled(side * 4, side * 4))

    def mascot_changed(self):
        ic = self.make_icon()
        self.app.setWindowIcon(ic)
        self.tray.setIcon(ic)
        self.mascot.update()
        self.chat.new_greeting()

    def configured(self):
        return config.ready(self.cfg)

    def _tray_clicked(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger,
                      QSystemTrayIcon.ActivationReason.DoubleClick):
            self.open_all()

    def enter_chat_mode(self):
        if not self.configured():
            self.show_settings()
            return
        if not self.mascot.chat_mode:
            self.mascot.vanish()
            self.mascot.chat_mode = True
            self.mascot.timer.start()
            self.chat.notice.hide()
            self.chat.new_greeting()
        self.settings.hide()
        self.chat.showNormal()
        self.chat.raise_()
        self.chat.activateWindow()

    def exit_chat_mode(self, show=True):
        if self.mascot.recording:
            self.mascot._stop_audio()
        self.mascot.chat_mode = False
        self.chat.hide()
        if show:
            self.show_mascot()

    def open_all(self):
        if self.mascot.chat_mode:
            self.enter_chat_mode()
            return
        if self.configured():
            self.show_mascot()
        self.show_settings()

    def show_settings(self):
        s = self.settings
        s.showNormal()
        s.raise_()
        s.activateWindow()

    def show_chats(self):
        self.settings.open_chats()
        self.show_settings()

    def show_mascot(self):
        if self.mascot.chat_mode:
            self.enter_chat_mode()
            return
        if self.configured():
            self.mascot.appear()

    def hide_all(self):
        self.exit_chat_mode(show=False)
        self.mascot.vanish()
        self.settings.hide()
        self.notify_background()

    def apply_settings(self):
        self.mascot.apply_settings()

    def notify_background(self):
        if not self.told and self.tray.isVisible():
            self.told = True
            self.tray.showMessage("Raposa IA", "Continuo aqui na bandeja. Clique no ícone do mascote para abrir.",
                                  self.tray.icon(), 4000)

    def quit(self):
        self.quitting = True
        self.mascot.vanish()
        for w in self.app.topLevelWidgets():     # inclui diálogos e menus abertos
            w.hide()
        self.tray.hide()
        self.app.exit(0)


def main():
    sock = QLocalSocket()
    app = QApplication(sys.argv)
    app.setApplicationName("Raposa IA")
    app.setDesktopFileName("raposa-ia")
    app.setQuitOnLastWindowClosed(False)

    sock.connectToServer(SOCKET)
    if sock.waitForConnected(300):  # já está aberto: só traz de volta
        sock.write(b"open")
        sock.waitForBytesWritten(500)
        return 0
    QLocalServer.removeServer(SOCKET)
    server = QLocalServer()
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(SOCKET)

    ctl = Controller(app)

    def incoming():
        c = server.nextPendingConnection()
        c.disconnected.connect(c.deleteLater)
        ctl.open_all()
    server.newConnection.connect(incoming)

    signal.signal(signal.SIGINT, signal.SIG_DFL)
    if ctl.configured():
        ctl.show_mascot()
        if "--background" not in sys.argv:
            ctl.show_chats()
    else:
        ctl.show_settings()
    code = app.exec()
    server.close()
    return code


if __name__ == "__main__":
    sys.exit(main())
