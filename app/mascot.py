"""O mascote no desktop: sprite arrastável, barra de chat e balão de fala."""
import base64
import io
import math
import mimetypes
import os
import random
import threading
import time
import wave

import ai
import config
import gemini
import mascots
import memory
import sprite
from PyQt6.QtCore import QObject, QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QCursor, QIcon, QPainter, QPen, QPixmap, QRegion, QTransform
from PyQt6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLineEdit, QMenu,
                             QPushButton, QTextBrowser, QVBoxLayout, QWidget)

try:
    from PyQt6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
except ImportError:
    QAudioSource = None


def flags(on_top):
    f = Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint
    if on_top:
        f |= Qt.WindowType.WindowStaysOnTopHint
    return f


def icon(kind, color="#e8ebf2"):
    pm = QPixmap(48, 48)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color), 4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    L = lambda a, b, c, d: p.drawLine(QPointF(a, b), QPointF(c, d))
    if kind == "edit":
        p.drawPolyline([QPointF(*q) for q in ((23, 9), (9, 9), (9, 39), (39, 39), (39, 25))])
        p.drawPolygon([QPointF(*q) for q in ((35, 6), (42, 13), (25, 30), (17, 31), (18, 23))])
    elif kind == "mic":
        for x, h in ((8, 5), (16, 14), (24, 20), (32, 11), (40, 4)):
            L(x, 24 - h, x, 24 + h)
    elif kind == "stop":
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(13, 13, 22, 22), 4, 4)
    elif kind == "plus":
        L(24, 9, 24, 39); L(9, 24, 39, 24)
    elif kind == "send":
        L(24, 39, 24, 9); L(24, 9, 11, 22); L(24, 9, 37, 22)
    elif kind == "expand":
        for q in (((9, 20), (9, 9), (20, 9)), ((28, 39), (39, 39), (39, 28))):
            p.drawPolyline([QPointF(*z) for z in q])
        L(10, 10, 20, 20); L(38, 38, 28, 28)
    elif kind == "close":
        L(12, 12, 36, 36); L(12, 36, 36, 12)
    p.end()
    return QIcon(pm)


BAR_STYLE = """
QFrame#pill { background: #1a1a1d; border: 1px solid #2c2c31; border-radius: 23px; }
QPushButton { background: transparent; border: none; border-radius: 17px; }
QPushButton:hover { background: #2d2d33; }
QPushButton#plus { background: #29292e; }
QPushButton#plus[on="true"] { background: #7a4708; }
QPushButton#send { background: #b8660a; }
QPushButton#send:hover { background: #f28c13; }
QLineEdit { background: transparent; border: none; color: #f1f1f3; font-size: 14px;
  selection-background-color: #f28c13; }
"""


def small_btn(kind, tip, slot, name=""):
    b = QPushButton()
    b.setIcon(icon(kind))
    b.setFixedSize(34, 34)
    b.setToolTip(tip)
    b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(slot)
    return b


class Thumb(QWidget):
    """Miniatura da imagem anexada, com um X no canto para remover."""

    def __init__(self, parent, on_remove, border="#f28c13"):
        super().__init__(parent)
        self.pix, self.border = QPixmap(), QColor(border)
        self.setFixedSize(84, 84)
        x = QPushButton(self)
        x.setIcon(icon("close", "#ffffff"))
        x.setIconSize(QSize(12, 12))
        x.setGeometry(60, 0, 24, 24)
        x.setToolTip("Remover imagem")
        x.setCursor(Qt.CursorShape.PointingHandCursor)
        x.setStyleSheet("QPushButton { background: #d7263d; border: 2px solid #ffffff; border-radius: 12px; }"
                        "QPushButton:hover { background: #ff3b52; }")
        x.clicked.connect(lambda: on_remove())
        self.hide()

    def set_path(self, path):
        self.pix = QPixmap(path) if path else QPixmap()
        if not self.pix.isNull():
            self.pix = self.pix.scaled(144, 144, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                                       Qt.TransformationMode.SmoothTransformation)
        self.setToolTip(os.path.basename(path) if path else "")
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        box = QRect(0, 10, 72, 72)
        p.fillRect(box, QColor("#1a1a1d"))
        if self.pix.isNull():
            p.setPen(QColor("#9a9aa2"))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, "imagem")
        else:
            src = QRect(0, 0, 144, 144)
            src.moveCenter(self.pix.rect().center())
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            p.drawPixmap(box, self.pix, src)
        p.setPen(QPen(self.border, 2))
        p.drawRect(box.adjusted(1, 1, -1, -1))
        p.end()


class Bar(QWidget):
    """Dois modos: pílula com 2 botões, ou campo de texto."""

    def __init__(self, m):
        super().__init__(m)
        self.m = m
        self.setStyleSheet(BAR_STYLE)
        self.attachment = None
        out = QVBoxLayout(self)
        out.setContentsMargins(0, 0, 0, 0)
        f = QFrame(objectName="pill")
        out.addWidget(f)
        h = QHBoxLayout(f)
        h.setContentsMargins(6, 6, 6, 6)
        self.plus = small_btn("plus", "Anexar uma imagem", self.pick, "plus")
        self.edit = QLineEdit(placeholderText="Iniciar novo chat")
        self.edit.returnPressed.connect(self.send)
        self.sendb = small_btn("send", "Enviar", self.send, "send")
        self.compose = small_btn("edit", "Escrever", lambda: self.set_mode(True))
        self.mic = small_btn("mic", "Falar pelo microfone", m.toggle_mic)
        self.expand = small_btn("expand", "Modo chat", m.ctl.enter_chat_mode)
        self.close_b = small_btn("close", "Fechar", lambda: self.set_mode(False))
        for w in (self.plus, self.edit, self.sendb, self.close_b, self.compose, self.mic, self.expand):
            h.addWidget(w)
        self.expanded = False
        self.set_mode(False)

    def set_mode(self, expanded):
        self.expanded = expanded
        for w in (self.plus, self.edit, self.sendb, self.close_b):
            w.setVisible(expanded)
        for w in (self.compose, self.mic, self.expand):
            w.setVisible(not expanded)
        self.setFixedSize(370 if expanded else 140, 48)
        self.m.place()
        if expanded:
            self.activateWindow()
            self.edit.setFocus()

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(self, "Anexar imagem", os.path.expanduser("~"),
                                              "Imagens (*.png *.jpg *.jpeg *.webp)")
        self.attach(path or None)

    def attach(self, path):
        self.attachment = path
        self.plus.setProperty("on", "true" if path else "false")
        self.plus.style().unpolish(self.plus)
        self.plus.style().polish(self.plus)
        self.plus.setToolTip(os.path.basename(path) if path else "Anexar uma imagem")
        self.m.thumb.set_path(path)
        self.m.place()

    def send(self):
        text = self.edit.text().strip()
        if (not text and not self.attachment) or self.m.busy:
            return
        parts = []
        if self.attachment:
            try:
                if os.path.getsize(self.attachment) > 15_000_000:
                    raise OSError("a imagem passa de 15 MB")
                with open(self.attachment, "rb") as f:
                    data = base64.b64encode(f.read()).decode()
            except OSError as e:
                self.m.say(f"Não consegui anexar: {e}")
                return
            parts.append({"inlineData": {"mimeType": mimetypes.guess_type(self.attachment)[0] or "image/png",
                                         "data": data}})
        parts.append({"text": text or "O que tem nessa imagem?"})
        self.edit.clear()
        self.attach(None)
        self.m.ask(parts)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.set_mode(False)


class Bubble(QWidget):
    def __init__(self, m):
        super().__init__(m)
        self.m = m
        self.hide()
        out = QVBoxLayout(self)
        out.setContentsMargins(0, 0, 0, 0)
        f = QFrame(objectName="b")
        out.addWidget(f)
        self.setStyleSheet("""
          QFrame#b { background: #1a1a1d; border: 1px solid #f28c13; border-radius: 16px; }
          QTextBrowser { background: transparent; border: none; color: #f1f1f3; font-size: 13px; }
          QPushButton { background: transparent; border: none; border-radius: 12px; }
          QPushButton:hover { background: #2d2d33; }
          QScrollBar:vertical { background: transparent; width: 6px; }
          QScrollBar::handle:vertical { background: #44444c; border-radius: 3px; }
          QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }""")
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 8, 6, 8)
        self.text = QTextBrowser()
        self.text.setOpenExternalLinks(True)
        h.addWidget(self.text)
        x = small_btn("close", "Fechar", self.dismiss)
        x.setFixedSize(24, 24)
        h.addWidget(x, 0, Qt.AlignmentFlag.AlignTop)
        self.resize(340, 60)

    def dismiss(self):
        self.hide()
        self.m.skip_typing()
        self.m.place()

    def message(self, md):
        self.text.ensurePolished()
        doc = self.text.document()
        doc.setDefaultFont(self.text.font())
        self.text.setMarkdown(md)
        doc.setTextWidth(280)
        self.setFixedSize(340, min(280, max(48, int(doc.size().height()) + 28)))
        self.show()
        self.m.place()
        sb = self.text.verticalScrollBar()
        sb.setValue(sb.maximum())


class Stream(QObject):
    chunk = pyqtSignal(int, str)
    end = pyqtSignal(int, str)


class Mascot(QWidget):
    def __init__(self, ctl):
        super().__init__(None)
        self.ctl, self.cfg = ctl, ctl.cfg
        self.setWindowFlags(flags(self.cfg["on_top"]))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Raposa IA")
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        self.mem = ctl.mem
        self.raw = ""
        self.busy = False
        self.req_id = 0
        self.full, self.shown, self.stream_done = "", 0, True
        self.recording = None
        self.drag_off = None
        self.dragging = False
        self.angle = self.spin = 0.0
        self.last_x = 0
        self.chat_mode = False
        self.anchor = QPoint()          # posição do mascote na tela
        self.sprite_rect = QRect()      # área do mascote dentro da janela
        self.t0 = time.monotonic()
        self.last_activity = self.t0
        self.blink_at, self.blink_end = self.t0 + 2, 0.0

        self.bubble = Bubble(self)
        self.thumb = Thumb(self, lambda: self.bar.attach(None))
        self.bar = Bar(self)
        self.sig = Stream()
        self.sig.chunk.connect(self._on_chunk)
        self.sig.end.connect(self._on_end)

        self.timer = QTimer(self, interval=33)
        self.timer.timeout.connect(self.tick)
        self.restore_position()

    # ---------- geometria
    # Uma janela só: mascote, barra e balão são posicionados em coordenadas de
    # tela e a janela vira o retângulo que envolve os três. A máscara deixa os
    # espaços vazios clicáveis para o que está atrás.
    def sprite_size(self):
        s = self.cfg["size"]
        return QSize((sprite.CW + 8) * s, (sprite.CH + 3) * s)

    def screen_rect(self):
        from PyQt6.QtGui import QGuiApplication
        c = self.anchor + QPoint(self.sprite_size().width() // 2, self.sprite_size().height() // 2)
        scr = QGuiApplication.screenAt(c) or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def restore_position(self):
        from PyQt6.QtGui import QGuiApplication
        p = self.cfg.get("pos")
        if isinstance(p, list) and len(p) == 2:
            pt = QPoint(int(p[0]), int(p[1]))
            if any(s.availableGeometry().contains(pt + QPoint(40, 40)) for s in QGuiApplication.screens()):
                self.anchor = pt
                self.place()
                return
        g = QGuiApplication.primaryScreen().availableGeometry()
        sz = self.sprite_size()
        self.anchor = QPoint(g.right() - sz.width() - 90, g.bottom() - sz.height() - 75)
        self.place()

    def place(self):
        if not hasattr(self, "bar"):
            return
        g = self.screen_rect()
        sp = QRect(self.anchor, self.sprite_size())
        cx = sp.x() + sp.width() // 2

        def clamp_x(w):
            return max(g.left() + 4, min(cx - w // 2, g.right() - w - 4))

        bw, bh = self.bar.width(), self.bar.height()
        by = sp.y() + sp.height()
        above = by + bh > g.bottom()
        if above:
            by = sp.y() - bh + 6 * self.cfg["size"]
        bar = QRect(clamp_x(bw), by, bw, bh)
        parts = [(None, sp), (self.bar, bar)]
        show_thumb = self.bar.expanded and bool(self.bar.attachment)
        self.thumb.setVisible(show_thumb)
        th = 0
        if show_thumb:      # logo em cima do botão +
            th = self.thumb.height()
            parts.append((self.thumb, QRect(bar.x() + 6, by - th - 2, self.thumb.width(), th)))
        if not self.bubble.isHidden():
            uw, uh = self.bubble.width(), self.bubble.height()
            top = (by - th if above else sp.y() + 6 * self.cfg["size"]) - uh - 6
            if top < g.top():
                top = (sp.y() + sp.height() if above else by + bh) + 6
            parts.append((self.bubble, QRect(clamp_x(uw), top, uw, uh)))
        win = QRect()
        for _, r in parts:
            win = win.united(r)
        self.setFixedSize(win.size())
        self.move(win.topLeft())
        mask = QRegion()
        for w, r in parts:
            local = r.translated(-win.topLeft())
            if w is None:
                self.sprite_rect = local
            else:
                w.move(local.topLeft())
            mask += QRegion(local)
        self.setMask(mask)
        if show_thumb:
            self.thumb.raise_()
        self.update()

    def appear(self):
        self.bar.show()
        self.place()
        self.show()
        self.place()
        self.raise_()
        self.last_activity = time.monotonic()
        self.timer.start()

    def vanish(self):
        if self.recording:
            self._stop_audio()
        self.bubble.hide()
        self.hide()
        self.timer.stop()
        self.skip_typing()

    def apply_settings(self):
        vis = self.isVisible()
        bub = not self.bubble.isHidden()
        self.setWindowFlags(flags(self.cfg["on_top"]))
        self.bubble.setVisible(bub)
        self.place()
        if vis:
            self.appear()

    def say(self, md):
        if self.chat_mode:
            if md != "…":
                self.ctl.chat.show_notice(md)
        else:
            self.bubble.message(md)

    # ---------- animação
    def state(self, now):
        if self.dragging:
            return "drag"
        if self.recording:
            return "listen"
        if self.shown < len(self.full):
            return "talk"
        if self.busy:
            return "think"
        if now - self.last_activity > 120 and not self.bar.expanded:
            return "sleep"
        return "idle"

    def tick(self):
        now = time.monotonic()
        if self.shown < len(self.full):
            self.last_activity = now
            self.shown = min(len(self.full), self.shown + 1 + (len(self.full) - self.shown) // 60)
            if not self.chat_mode:
                self.say(self.full[:self.shown])
        if now > self.blink_at:
            self.blink_end = now + 0.14
            self.blink_at = now + random.uniform(2, 5.5)
        # pêndulo com mola enquanto é arrastada
        target = 0.0
        if self.dragging:
            vx = self.anchor.x() - self.last_x
            target = max(-32, min(32, vx * 1.3))
        self.last_x = self.anchor.x()
        self.spin = (self.spin + (target - self.angle) * 0.18) * 0.82
        self.angle += self.spin
        if self.recording and now - self.recording["t"] > 60:
            self.toggle_mic()
        self.update()

    def paintEvent(self, e):
        now = time.monotonic()
        st = self.state(now)
        mo = "none"
        if st == "talk":
            mo = ("none", "small", "big", "mid", "small", "big")[int(now * 8) % 6]
        img = sprite.frame(st, now - self.t0, mo, blink=now < self.blink_end,
                           mascot=self.cfg["mascot"])
        s = self.cfg["size"]
        p = QPainter(self)
        w, h = sprite.CW * s, sprite.CH * s
        tr = QTransform()
        p.setClipRect(self.sprite_rect)
        tr.translate(self.sprite_rect.x() + self.sprite_rect.width() / 2,
                     self.sprite_rect.y() + (sprite.PAD_TOP + 4) * s)
        tr.rotate(self.angle)
        tr.translate(-(sprite.PAD_X + 10) * s, -(sprite.PAD_TOP + 4) * s)
        p.setTransform(tr)
        p.drawImage(QRectF(0, 0, w, h), img)
        p.end()

    # ---------- mouse
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.sprite_rect.contains(e.position().toPoint()):
            self.drag_off = e.globalPosition().toPoint() - self.anchor
            self.press = e.globalPosition().toPoint()
            self.last_activity = time.monotonic()

    def mouseMoveEvent(self, e):
        if self.drag_off is None:
            return
        g = e.globalPosition().toPoint()
        if not self.dragging and (g - self.press).manhattanLength() > 6:
            self.dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        if self.dragging:
            self.anchor = g - self.drag_off
            self.place()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton or self.drag_off is None:
            return
        if self.dragging:
            self.cfg["pos"] = [self.anchor.x(), self.anchor.y()]
            try:
                config.save(self.cfg)
            except OSError:
                pass
        else:
            self.bar.set_mode(not self.bar.expanded)
        self.drag_off, self.dragging = None, False
        self.last_activity = time.monotonic()
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def contextMenuEvent(self, e):
        if not self.sprite_rect.contains(e.pos()):
            return
        m = QMenu()
        m.addAction("Conversar", lambda: self.bar.set_mode(True))
        m.addAction("Modo chat", self.ctl.enter_chat_mode)
        m.addAction("Nova conversa", self.new_chat)
        m.addAction("Meus chats", self.ctl.show_chats)
        m.addSeparator()
        m.addAction("Configurações", self.ctl.show_settings)
        m.addAction("Esconder na bandeja", self.ctl.hide_all)
        m.addSeparator()
        m.addAction("Sair", self.ctl.quit)
        m.exec(QCursor.pos())

    # ---------- conversa
    def _cancel(self):
        self.req_id += 1
        if self.recording:
            self._stop_audio()
        self.busy = False
        self.raw, self.full, self.shown = "", "", 0
        self.bubble.hide()

    def reset_chat(self):
        self._cancel()
        self.mem.clear_history()

    def new_chat(self):
        self._cancel()
        self.mem.new_chat()
        self.appear()
        self.bar.set_mode(True)

    def open_chat(self, chat_id):
        if chat_id != self.mem.current["id"]:
            self._cancel()
            self.mem.select(chat_id)
        self.appear()
        self.bar.set_mode(True)
        h = self.mem.history
        if h and not self.busy and not self.recording and h[-1]["role"] == "model":
            self.say(h[-1]["parts"][0].get("text", ""))

    def skip_typing(self):
        self.shown = len(self.full)

    def ask(self, parts):
        if not config.ready(self.cfg):
            self.ctl.show_settings()
            return
        if self.chat_mode:
            self.ctl.chat.notice.hide()
        self.req_id += 1
        rid = self.req_id
        self.busy, self.raw, self.full, self.shown = True, "", "", 0
        self.snapshot = list(self.mem.facts)
        self.user_turn = {"role": "user", "parts": parts}
        contents = self.mem.history[-30:] + [self.user_turn]
        who = mascots.current(self.cfg)
        system = (f"Seu nome é {who['name']}. Você é {who['species']} e vive no desktop do usuário "
                  "como mascote e assistente. Responda no idioma do usuário. "
                  + who["personality"] + self.mem.prompt(self.snapshot))
        ai.configure(self.cfg["freellm_url"])
        prov = self.cfg["provider"]
        key, model = self.cfg["keys"][prov], self.cfg["models"][prov]
        self.say("…")

        def work():
            err = ""
            try:
                for piece in ai.stream_chat(prov, key, model, system, contents):
                    if rid != self.req_id:
                        return
                    self.sig.chunk.emit(rid, piece)
            except gemini.GeminiError as ex:
                err = str(ex)
            except Exception as ex:  # noqa: BLE001
                err = f"Erro inesperado: {ex}"
            self.sig.end.emit(rid, err)
        threading.Thread(target=work, daemon=True).start()

    def _on_chunk(self, rid, piece):
        if rid == self.req_id:
            self.raw += piece
            self.full = memory.visible(self.raw)

    def _on_end(self, rid, err):
        if rid != self.req_id:
            return
        self.busy = False
        if err:
            self.raw, self.full, self.shown = "", "", 0
            self.say(err)
        elif not self.raw.strip():
            self.say("O modelo não respondeu nada. Tente de novo.")
        else:
            self.mem.apply(self.raw, self.snapshot)
            if not self.full:
                self.full = "Certo!"
            self.mem.add_turn(self.user_turn["parts"], self.full)

    # ---------- microfone
    def toggle_mic(self):
        if self.recording:
            rate, pcm = self.recording["rate"], self._stop_audio()
            if len(pcm) < rate // 2:
                self.say("Não ouvi nada. Confira o microfone nas configurações de som.")
                return
            buf = io.BytesIO()
            with wave.open(buf, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
                w.writeframes(bytes(pcm))
            self.ask([{"inlineData": {"mimeType": "audio/wav",
                                      "data": base64.b64encode(buf.getvalue()).decode()}},
                      {"text": "Esta é a minha mensagem de voz. Responda ao que eu disse."}])
            return
        if self.busy:
            return
        if QAudioSource is None:
            self.say("Falta o pacote de áudio: `sudo apt install python3-pyqt6.qtmultimedia`")
            return
        dev = QMediaDevices.defaultAudioInput()
        if dev.isNull():
            self.say("Não encontrei nenhum microfone.")
            return
        fmt = QAudioFormat()
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        for rate in (16000, 48000, 44100):
            fmt.setSampleRate(rate)
            if dev.isFormatSupported(fmt):
                break
        src = QAudioSource(dev, fmt, self)
        io_dev = src.start()
        if io_dev is None:
            self.say("Não consegui abrir o microfone.")
            return
        rec = {"src": src, "pcm": bytearray(), "rate": rate, "t": time.monotonic()}
        io_dev.readyRead.connect(lambda: rec["pcm"].extend(bytes(io_dev.readAll())))
        rec["io"] = io_dev
        self.recording = rec
        self.bar.mic.setIcon(icon("stop", "#ff6b6b"))
        self.say("Estou ouvindo… clique no botão vermelho para enviar.")

    def _stop_audio(self):
        rec, self.recording = self.recording, None
        rec["pcm"].extend(bytes(rec["io"].readAll()))
        rec["src"].stop()
        rec["src"].deleteLater()
        self.bar.mic.setIcon(icon("mic"))
        return rec["pcm"]
