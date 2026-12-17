"""Modo chat: janela grande com o mascote à esquerda e diálogo em estilo de RPG."""
import base64
import datetime
import mimetypes
import os
import random
import time

import mascots
import sprite
from mascot import Thumb, icon
from PyQt6.QtCore import QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QLinearGradient, QPainter
from PyQt6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                             QListWidgetItem, QPushButton, QScrollArea, QVBoxLayout, QWidget)

GREETINGS = {
    "fox": {
        "manhã": ["Bom dia! Já tomou café?", "Bom dia! O que vamos aprontar hoje?"],
        "tarde": ["Boa tarde! Em que eu te ajudo?", "Boa tarde! Tô de orelhas em pé."],
        "noite": ["Boa noite! Como foi o seu dia?", "Boa noite! Bora conversar?"],
        "madrugada": ["Ainda acordado? Fala comigo.", "Madrugada, é? Tô aqui com você."],
    },
    "kitsune": {
        "manhã": ["Bom dia. O sol veio te ver.", "Bom dia. Que caminho seguimos hoje?"],
        "tarde": ["Boa tarde. O que te traz ao meu templo?", "Boa tarde. Pergunte, eu escuto."],
        "noite": ["Boa noite. A lua guardou o seu lugar.", "Boa noite. Conte-me do seu dia."],
        "madrugada": ["A hora dos espíritos. O que te mantém desperto?", "Poucos me visitam a esta hora."],
    },
}


def period():
    h = datetime.datetime.now().hour
    return "madrugada" if h < 5 else "manhã" if h < 12 else "tarde" if h < 18 else "noite"


SKIES = {"manhã": ("#2b3f6b", "#8a5a62"), "tarde": ("#263a66", "#70465f"),
         "noite": ("#090d1f", "#211638"), "madrugada": ("#05070f", "#151027")}

STYLE = """
QLabel { color: #e9e6f2; font-size: 14px; }
QFrame#dialog { background: #100d1c; border: 3px solid #f7ecd6; border-radius: 0; }
QLabel#greet { font-size: 24px; font-weight: 600; color: #f7ecd6; }
QLabel#tag { background: #f28c13; color: #170d00; font-weight: 700; padding: 5px 14px; }
QFrame#input { background: #100d1c; border: 3px solid #f28c13; border-radius: 0; }
QFrame#input QLineEdit { background: transparent; border: none; color: #f7ecd6; font-size: 15px;
  padding: 8px; selection-background-color: #f28c13; }
QFrame#input QPushButton { background: #211b35; border: none; border-radius: 0; }
QFrame#input QPushButton:hover { background: #3a2e5a; }
QFrame#input QPushButton#send { background: #f28c13; }
QFrame#input QPushButton[on="true"] { background: #7a4708; }
QLabel#me { background: #3a2a18; border: 2px solid #f28c13; padding: 10px 13px; }
QLabel#bot { background: #100d1c; border: 2px solid #f7ecd6; padding: 10px 13px; }
QLabel#notice { color: #ffb4a2; padding: 6px; }
QScrollArea, QWidget#msgs { background: transparent; border: none; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: #4a3d70; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QFrame#side { background: rgba(8, 6, 16, 175); border: none; border-left: 3px solid #2e2548; }
QLabel#sidetitle { color: #f28c13; font-weight: 700; letter-spacing: 2px; }
QListWidget { background: transparent; border: none; color: #cfc8e2; font-size: 13px; outline: none; }
QListWidget::item { padding: 10px 8px; border-left: 3px solid transparent; }
QListWidget::item:hover { background: #1c1630; }
QListWidget::item:selected { background: #241b3d; color: #ffffff; border-left: 3px solid #f28c13; }
QPushButton#flat { background: #1c1630; color: #e9e6f2; border: 2px solid #3a2e5a; border-radius: 0;
  padding: 10px; font-size: 13px; }
QPushButton#flat:hover { border-color: #f28c13; }
"""


class Stage(QWidget):
    """O palco do mascote. Segurar o clique nele deixa ele bravo."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.held = False
        self.setFixedWidth(290)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mousePressEvent(self, e):
        self.held = e.button() == Qt.MouseButton.LeftButton

    def mouseReleaseEvent(self, e):
        self.held = False

    def paintEvent(self, e):
        m, now = self.win.m, time.monotonic()
        st = "drag" if self.held else m.state(now)
        if st in ("idle", "sleep") and self.win.greeting_typing():
            st = "talk"
        mo = ("none", "small", "big", "mid", "small", "big")[int(now * 8) % 6] if st == "talk" else "none"
        img = sprite.frame(st, now - m.t0, mo, blink=now < m.blink_end, mascot=m.cfg["mascot"])
        s = 7
        w, h = sprite.CW * s, sprite.CH * s
        x, y = (self.width() - w) // 2, (self.height() - h) // 2 - 20
        p = QPainter(self)
        p.fillRect(x + 8 * s, y + h - s, 22 * s, s, QColor(0, 0, 0, 90))
        p.fillRect(x + 10 * s, y + h, 18 * s, s, QColor(0, 0, 0, 55))
        p.drawImage(QRectF(x, y, w, h), img)
        p.end()


class ChatWindow(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl, self.m = ctl, ctl.mascot
        self.mem = ctl.mem
        self.attachment = None
        self.sent_text = ""
        self.signature = None
        self.labels = []
        self.greet_text, self.greet_t0 = "", 0.0
        self.setWindowTitle("Raposa IA - Modo chat")
        self.setStyleSheet(STYLE)
        self.setMinimumSize(980, 600)
        self.resize(1280, 780)
        rng = random.Random(7)
        self.stars = [(rng.random(), rng.random(), rng.choice((2, 2, 3)), rng.random() * 6) for _ in range(90)]

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.stage = Stage(self)
        root.addWidget(self.stage)

        mid = QHBoxLayout()
        mid.setContentsMargins(0, 22, 26, 22)
        root.addLayout(mid, 1)
        colw = QWidget()
        colw.setMaximumWidth(800)
        mid.addStretch(1)
        mid.addWidget(colw, 20)
        mid.addStretch(1)
        col = self.col = QVBoxLayout(colw)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        self.top_space = QWidget()
        col.addWidget(self.top_space, 4)
        self.tag = QLabel(objectName="tag")
        col.addWidget(self.tag, 0, Qt.AlignmentFlag.AlignLeft)
        self.dialog = QFrame(objectName="dialog")
        dl = QVBoxLayout(self.dialog)
        dl.setContentsMargins(22, 26, 22, 26)
        self.greet = QLabel(objectName="greet", wordWrap=True, alignment=Qt.AlignmentFlag.AlignCenter)
        self.greet.setMinimumHeight(66)
        dl.addWidget(self.greet)
        col.addWidget(self.dialog)

        self.scroll = QScrollArea(widgetResizable=True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        box = QWidget(objectName="msgs")
        self.msgs = QVBoxLayout(box)
        self.msgs.setContentsMargins(0, 0, 12, 0)
        self.msgs.setSpacing(12)
        self.msgs.addStretch()
        self.scroll.setWidget(box)
        bar = self.scroll.verticalScrollBar()
        self.stick = True
        bar.rangeChanged.connect(lambda *_: self.stick and bar.setValue(bar.maximum()))
        bar.valueChanged.connect(lambda v: setattr(self, "stick", v >= bar.maximum() - 30))
        col.addWidget(self.scroll, 20)

        self.notice = QLabel(objectName="notice", wordWrap=True)
        self.notice.hide()
        col.addWidget(self.notice)
        col.addSpacing(8)
        trow = QHBoxLayout()
        trow.setContentsMargins(11, 0, 0, 6)
        self.thumb = Thumb(None, lambda: self.attach(None))
        trow.addWidget(self.thumb)
        trow.addStretch()
        col.addLayout(trow)
        col.addSpacing(2)
        inp = QFrame(objectName="input")
        h = QHBoxLayout(inp)
        h.setContentsMargins(8, 8, 8, 8)
        self.plus = self._btn("plus", "Anexar uma imagem", self.pick)
        self.edit = QLineEdit(placeholderText="Escreva aqui…")
        self.edit.returnPressed.connect(self.send)
        self.mic = self._btn("mic", "Falar pelo microfone", self.m.toggle_mic)
        sendb = self._btn("send", "Enviar", self.send)
        sendb.setObjectName("send")
        for w in (self.plus, self.edit, self.mic, sendb):
            h.addWidget(w)
        col.addWidget(inp)
        self.bottom_space = QWidget()
        col.addWidget(self.bottom_space, 5)

        side = QFrame(objectName="side")
        side.setFixedWidth(250)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 22, 14, 18)
        sl.setSpacing(10)
        sl.addWidget(QLabel("CONVERSAS", objectName="sidetitle"))
        new = QPushButton("+ Nova conversa", objectName="flat")
        new.clicked.connect(self.new_chat)
        sl.addWidget(new)
        self.list = QListWidget()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(self.pick_chat)
        sl.addWidget(self.list, 1)
        for text, slot in (("Configurações", ctl.show_settings), ("Voltar pro desktop", lambda: ctl.exit_chat_mode())):
            b = QPushButton(text, objectName="flat")
            b.clicked.connect(slot)
            sl.addWidget(b)
        root.addWidget(side)

        self.timer = QTimer(self, interval=40)
        self.timer.timeout.connect(self.tick)

    def _btn(self, kind, tip, slot):
        b = QPushButton()
        b.setIcon(icon(kind))
        b.setFixedSize(38, 38)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setAutoDefault(False)
        b.clicked.connect(slot)
        return b

    def new_greeting(self):
        options = GREETINGS.get(self.m.cfg["mascot"], GREETINGS["fox"])[period()]
        self.greet_text, self.greet_t0 = random.choice(options), time.monotonic()

    def greeting_typing(self):
        return self.dialog.isVisible() and (time.monotonic() - self.greet_t0) * 28 < len(self.greet_text)

    def show_notice(self, text):
        self.notice.setText(text)
        self.notice.show()
        if self.sent_text and not self.m.recording and not self.edit.text():
            self.edit.setText(self.sent_text)
        self.sent_text = ""

    def attach(self, path):
        self.attachment = path
        self.plus.setProperty("on", "true" if path else "false")
        self.plus.style().unpolish(self.plus)
        self.plus.style().polish(self.plus)
        self.plus.setToolTip(os.path.basename(path) if path else "Anexar uma imagem")
        self.thumb.set_path(path)
        self.thumb.setVisible(bool(path))

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Anexar imagem", os.path.expanduser("~"),
                                              "Imagens (*.png *.jpg *.jpeg *.webp)")
        self.attach(path or None)

    def send(self):
        text = self.edit.text().strip()
        if (not text and not self.attachment) or self.m.busy or self.m.recording:
            return
        parts = []
        if self.attachment:
            try:
                if os.path.getsize(self.attachment) > 15_000_000:
                    raise OSError("a imagem passa de 15 MB")
                with open(self.attachment, "rb") as f:
                    data = base64.b64encode(f.read()).decode()
            except OSError as e:
                self.show_notice(f"Não consegui anexar: {e}")
                return
            parts.append({"inlineData": {"mimeType": mimetypes.guess_type(self.attachment)[0] or "image/png",
                                         "data": data}})
        parts.append({"text": text or "O que tem nessa imagem?"})
        self.edit.clear()
        self.attach(None)
        self.notice.hide()
        self.m.ask(parts)
        self.sent_text = text
        self.stick = True

    def new_chat(self):
        self.m._cancel()
        self.mem.new_chat()
        self.notice.hide()
        self.new_greeting()
        self.edit.setFocus()

    def pick_chat(self, item):
        cid = item.data(Qt.ItemDataRole.UserRole)
        if cid != self.mem.current["id"]:
            self.m._cancel()
            self.mem.select(cid)
            self.notice.hide()
            self.stick = True

    @staticmethod
    def _shown(role, text):
        mark = "[o usuário enviou um arquivo aqui]"
        if role == "user" and mark in text:
            rest = text.replace(mark, "")
            return "(mensagem de voz)" if "minha mensagem de voz" in rest else "(imagem) " + rest
        return text

    def messages(self):
        m = self.m
        out = [(t["role"], self._shown(t["role"], "".join(p.get("text", "") for p in t["parts"])))
               for t in self.mem.history]
        typing = m.shown < len(m.full)
        if m.busy:
            parts = m.user_turn["parts"]
            audio = any(p.get("inlineData", {}).get("mimeType", "").startswith("audio") for p in parts)
            out += [("user", "(mensagem de voz)" if audio else parts[-1].get("text", "")),
                    ("model", m.full[:m.shown] or "…")]
        elif typing and out and out[-1][0] == "model":
            out[-1] = ("model", m.full[:m.shown] or "…")
        return out

    def tick(self):
        if self.m.busy:
            self.notice.hide()
        else:
            self.sent_text = ""
        msgs = self.messages()
        empty = not msgs
        for w in (self.dialog, self.tag, self.top_space, self.bottom_space):
            w.setVisible(empty)
        self.scroll.setVisible(not empty)
        if empty:
            n = int((time.monotonic() - self.greet_t0) * 28)
            self.greet.setText(self.greet_text[:n])
        name = mascots.current(self.m.cfg)["name"]
        self.tag.setText(name)

        roles = [r for r, _ in msgs]
        if roles != [r for r, _, _ in self.labels]:
            for _, _, row in self.labels:
                row.deleteLater()
            self.labels = []
            for role, _ in msgs:
                row = QWidget()
                hl = QHBoxLayout(row)
                hl.setContentsMargins(0, 0, 0, 0)
                lab = QLabel(wordWrap=True, objectName="me" if role == "user" else "bot")
                lab.setTextFormat(Qt.TextFormat.PlainText if role == "user" else Qt.TextFormat.MarkdownText)
                lab.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                if role == "user":
                    hl.addStretch(1)
                    hl.addWidget(lab, 4)
                else:
                    hl.addWidget(lab, 7)
                    hl.addStretch(1)
                self.msgs.insertWidget(self.msgs.count() - 1, row)
                self.labels.append((role, lab, row))
        for (_, text), (_, lab, _) in zip(msgs, self.labels):
            if lab.text() != text:
                lab.setText(text)

        sig = ([(c["id"], c["title"]) for c in self.mem.chats], self.mem.current["id"])
        if sig != self.signature:
            self.signature = sig
            self.list.clear()
            for c in self.mem.chats:
                it = QListWidgetItem(c["title"])
                it.setData(Qt.ItemDataRole.UserRole, c["id"])
                self.list.addItem(it)
                if c is self.mem.current:
                    self.list.setCurrentItem(it)
        rec = bool(self.m.recording)
        if rec != getattr(self, "_rec", None):
            self._rec = rec
            self.mic.setIcon(icon("stop", "#ff6b6b") if rec else icon("mic"))
        self.stage.update()
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        a, b = SKIES[period()]
        g = QLinearGradient(0, 0, 0, self.height())
        g.setColorAt(0, QColor(a))
        g.setColorAt(1, QColor(b))
        p.fillRect(self.rect(), g)
        now = time.monotonic()
        dim = 0.35 if period() in ("manhã", "tarde") else 1.0
        for x, y, s, ph in self.stars:
            tw = 0.55 + 0.45 * abs(((now * 0.35 + ph) % 2) - 1)
            p.fillRect(int(x * self.width()), int(y * self.height()), s, s,
                       QColor(247, 236, 214, int(150 * tw * dim)))
        p.end()

    def showEvent(self, e):
        self.tick()
        self.timer.start()
        self.edit.setFocus()
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        if self.ctl.quitting:
            e.accept()
            return
        e.ignore()
        self.ctl.exit_chat_mode()
