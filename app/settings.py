"""Janela de setup inicial (key -> modelo) e de configurações."""
import threading

import ai
import config
import gemini
import mascots
import sprite
from PyQt6.QtCore import QObject, QSize, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices, QIcon, QPixmap
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                             QInputDialog, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QSlider, QStackedWidget,
                             QVBoxLayout, QWidget)

STYLE = """
QWidget#win { background: #0b0f1a; }
QLabel { color: #c9cfdd; font-size: 13px; }
QLabel#title { color: #ffffff; font-size: 22px; font-weight: 600; }
QLabel#err { color: #ff8f8f; }
QLabel#ok { color: #7fe0a2; }
QLineEdit, QComboBox, QPlainTextEdit, QListWidget {
  background: #171c2b; color: #f1f3f8; border: 1px solid #2b3245; border-radius: 10px;
  padding: 8px; font-size: 13px; selection-background-color: #f28c13; }
QLineEdit:focus, QComboBox:focus, QPlainTextEdit:focus { border-color: #f28c13; }
QComboBox QAbstractItemView { background: #171c2b; color: #f1f3f8; selection-background-color: #b8660a; }
QPushButton { background: #1d2333; color: #e8ebf2; border: none; border-radius: 10px;
  padding: 10px 16px; font-size: 13px; }
QPushButton:hover { background: #283045; }
QPushButton#primary { background: #f28c13; color: #170d00; font-weight: 600; }
QPushButton#primary:hover { background: #ff9f2e; }
QPushButton:disabled, QPushButton#primary:disabled { background: #23283a; color: #646c80; }
QPushButton#link { background: transparent; color: #f2a545; padding: 4px; }
QListWidget::item { padding: 5px; border-radius: 6px; }
QListWidget::item:selected { background: #7a4708; }
QCheckBox { color: #c9cfdd; spacing: 8px; }
QSlider::groove:horizontal { height: 4px; background: #2b3245; border-radius: 2px; }
QSlider::handle:horizontal { background: #f28c13; width: 16px; margin: -6px 0; border-radius: 8px; }
"""


class Job(QObject):
    done = pyqtSignal(object, str)

    def run(self, fn, *args):
        def work():
            try:
                self.done.emit(fn(*args), "")
            except gemini.GeminiError as e:
                self.done.emit(None, str(e))
            except Exception as e:  # noqa: BLE001
                self.done.emit(None, f"Erro inesperado: {e}")
        threading.Thread(target=work, daemon=True).start()


def label(text, name=""):
    l = QLabel(text)
    l.setWordWrap(True)
    l.setObjectName(name)
    return l


def button(text, slot, name=""):
    b = QPushButton(text)
    b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(slot)
    return b


class SettingsWindow(QWidget):
    def __init__(self, ctl):
        super().__init__()
        self.ctl, self.cfg = ctl, ctl.cfg
        self.setObjectName("win")
        self.setWindowTitle("Raposa IA")
        self.setStyleSheet(STYLE)
        self.setFixedSize(440, 690)

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 14, 28, 22)
        self.fox = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.fox.setFixedHeight(150)
        root.addWidget(self.fox)
        self.stack = QStackedWidget()
        root.addWidget(self.stack)
        self.stack.currentChanged.connect(self._page_changed)
        self._t = 0.0
        self.timer = QTimer(self, interval=80)
        self.timer.timeout.connect(self._animate)

        self.key_job = Job()
        self.key_job.done.connect(self._key_checked)
        self.model_job = Job()
        self.model_job.done.connect(self._model_checked)
        self.pending_key = ""
        self.pending_provider = self.cfg["provider"]

        self.stack.addWidget(self._page_key())
        self.stack.addWidget(self._page_model())
        self.stack.addWidget(self._page_main())
        self.stack.addWidget(self._page_memory())
        self.stack.addWidget(self._page_chats())
        self.stack.addWidget(self._page_mascots())
        self.stack.setCurrentIndex(2 if config.ready(self.cfg) else 0)

    def _page(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(10)
        return w, l

    def _page_key(self):
        w, l = self._page()
        l.addWidget(label("Vamos começar", "title"))
        l.addWidget(label("Passo 1 de 2. Escolha a IA e cole a sua API key. "
                          "Ela fica salva só no seu computador."))
        self.prov = QComboBox()
        for pid, info in ai.PROVIDERS.items():
            self.prov.addItem(info["label"], pid)
        self.prov.setCurrentIndex(max(0, self.prov.findData(self.cfg["provider"])))
        self.prov.currentIndexChanged.connect(self._provider_changed)
        l.addWidget(self.prov)
        self.url_label = label("Endereço do FreeLLMAPI")
        l.addWidget(self.url_label)
        self.url_edit = QLineEdit(self.cfg["freellm_url"], placeholderText="http://localhost:3001/v1")
        l.addWidget(self.url_edit)
        self.key_edit = QLineEdit(placeholderText="Cole a API key aqui")
        self.key_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_edit.returnPressed.connect(self._check_key)
        l.addWidget(self.key_edit)
        show = QCheckBox("Mostrar a key")
        show.toggled.connect(lambda v: self.key_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if v else QLineEdit.EchoMode.Password))
        l.addWidget(show)
        self.key_msg = label("", "err")
        l.addWidget(self.key_msg)
        self.key_btn = button("Confirmar", self._check_key, "primary")
        l.addWidget(self.key_btn)
        l.addWidget(button("Não tenho uma key: criar uma", lambda: QDesktopServices.openUrl(
                    QUrl(ai.PROVIDERS[self.prov.currentData()]["url"])), "link"))
        self.key_back = button("Voltar", self._back)
        l.addWidget(self.key_back)
        l.addStretch()
        self._provider_changed()
        return w

    def _provider_changed(self):
        saved = self.cfg["keys"].get(self.prov.currentData())
        is_free = self.prov.currentData() == "freellm"
        self.url_label.setVisible(is_free)
        self.url_edit.setVisible(is_free)
        self.key_edit.clear()
        self.key_edit.setPlaceholderText("Key já salva. Confirme ou cole outra" if saved
                                         else "Cole a API key aqui")
        self.key_msg_clear = True
        if hasattr(self, "key_msg"):
            self.key_msg.setText("")

    def _page_model(self):
        w, l = self._page()
        l.addWidget(label("Escolha o modelo", "title"))
        l.addWidget(label("Passo 2 de 2. API key válida! Estes são os modelos de chat que ela "
                          "enxerga."))
        self.combo = QComboBox()
        l.addWidget(self.combo)
        self.model_msg = label("", "err")
        l.addWidget(self.model_msg)
        self.model_btn = button("Confirmar", self._check_model, "primary")
        l.addWidget(self.model_btn)
        l.addWidget(button("Voltar", self._back))
        l.addStretch()
        return w

    def _page_main(self):
        w, l = self._page()
        l.setSpacing(7)
        l.addWidget(label("Configurações", "title"))
        self.model_lbl = label("", "ok")
        l.addWidget(self.model_lbl)
        row = QHBoxLayout()
        row.addWidget(button("Trocar modelo", self._change_model))
        row.addWidget(button("IA e API keys", self._change_key))
        l.addLayout(row)
        l.addWidget(button("Escolher mascote", self._open_mascots, "primary"))
        row = QHBoxLayout()
        row.addWidget(button("Meus chats", self.open_chats))
        row.addWidget(button("Memória", self._open_memory))
        l.addLayout(row)
        l.addWidget(label("Nome do mascote"))
        self.name_edit = QLineEdit(mascots.current(self.cfg)["name"], maxLength=40)
        l.addWidget(self.name_edit)
        l.addWidget(label("Personalidade"))
        self.pers = QPlainTextEdit(mascots.current(self.cfg)["personality"])
        self.pers.setFixedHeight(48)
        l.addWidget(self.pers)
        l.addWidget(label("Tamanho do mascote"))
        self.size = QSlider(Qt.Orientation.Horizontal, minimum=3, maximum=9)
        self.size.setValue(self.cfg["size"])
        l.addWidget(self.size)
        self.top = QCheckBox("Ficar por cima das outras janelas")
        self.top.setChecked(self.cfg["on_top"])
        l.addWidget(self.top)
        self.auto = QCheckBox("Iniciar junto com o sistema")
        self.auto.setChecked(config.AUTOSTART.exists())
        l.addWidget(self.auto)
        self.main_msg = label("", "ok")
        l.addWidget(self.main_msg)
        row = QHBoxLayout()
        row.addWidget(button("Salvar", self._save, "primary"))
        row.addWidget(button("Mostrar mascote", self.ctl.show_mascot))
        l.addLayout(row)
        l.addWidget(button("Sair do app completamente", self.ctl.quit, "link"))
        l.addStretch()
        self._refresh_model_label()
        return w

    def _page_memory(self):
        w, l = self._page()
        mem = self.ctl.mem
        l.addWidget(label("Memória", "title"))
        hist = QCheckBox("Salvar o histórico das conversas")
        hist.setChecked(self.cfg["save_history"])
        hist.toggled.connect(lambda v: self._set_flag("save_history", v))
        l.addWidget(hist)
        facts = QCheckBox("Lembrar de coisas sobre mim")
        facts.setChecked(self.cfg["use_facts"])
        facts.toggled.connect(lambda v: self._set_flag("use_facts", v))
        l.addWidget(facts)
        l.addWidget(label("O que o mascote sabe sobre você:"))
        self.facts_list = QListWidget()
        self.facts_list.setWordWrap(True)
        self.facts_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        l.addWidget(self.facts_list, 1)
        row = QHBoxLayout()
        self.fact_edit = QLineEdit(placeholderText="Adicionar uma memória…", maxLength=300)
        self.fact_edit.returnPressed.connect(self._add_fact)
        row.addWidget(self.fact_edit)
        row.addWidget(button("Adicionar", self._add_fact, "primary"))
        l.addLayout(row)
        l.addWidget(button("Apagar as memórias selecionadas", lambda: mem.remove_facts(
            [i.text() for i in self.facts_list.selectedItems()])))
        l.addWidget(button("Apagar todos os chats", self._clear_history))
        l.addWidget(button("Voltar", self._back))
        mem.on_change = self._refresh_facts
        self._refresh_facts()
        return w

    def _refresh_facts(self):
        self.facts_list.clear()
        self.facts_list.addItems(self.ctl.mem.facts)

    def _open_memory(self):
        self._refresh_facts()
        self.stack.setCurrentIndex(3)

    def _add_fact(self):
        self.ctl.mem.add_fact(self.fact_edit.text())
        self.fact_edit.clear()

    def _set_flag(self, key, value):
        self.cfg[key] = value
        try:
            config.save(self.cfg)
        except OSError as e:
            QMessageBox.warning(self, "Raposa IA", f"Não consegui salvar: {e}")
        if key == "save_history":
            self.ctl.mem.save_history()

    def _clear_history(self):
        yes = QMessageBox.StandardButton.Yes
        if QMessageBox.question(self, "Raposa IA", "Apagar todos os chats e o histórico deles?") == yes:
            self.ctl.mascot.reset_chat()

    def _page_chats(self):
        w, l = self._page()
        l.addWidget(label("Seus chats", "title"))
        l.addWidget(label("Escolha em qual conversa você quer entrar."))
        self.chats_list = QListWidget()
        self.chats_list.setWordWrap(True)
        self.chats_list.itemDoubleClicked.connect(self._open_chat)
        l.addWidget(self.chats_list, 1)
        l.addWidget(button("Conversar neste chat", self._open_chat, "primary"))
        l.addWidget(button("+ Nova conversa", self._new_chat))
        row = QHBoxLayout()
        row.addWidget(button("Renomear", self._rename_chat))
        row.addWidget(button("Apagar", self._delete_chat))
        l.addLayout(row)
        l.addWidget(button("Configurações", lambda: self.stack.setCurrentIndex(2)))
        return w

    def open_chats(self):
        if not config.ready(self.cfg):
            return
        self._refresh_chats()
        self.stack.setCurrentIndex(4)

    def _refresh_chats(self):
        mem = self.ctl.mem
        self.chats_list.clear()
        for c in mem.chats:
            n = len(c["history"]) // 2
            sub = "vazio" if not n else f"{n} " + ("mensagem" if n == 1 else "mensagens")
            it = QListWidgetItem(f"{c['title']}\n{sub}")
            it.setData(Qt.ItemDataRole.UserRole, c["id"])
            self.chats_list.addItem(it)
            if c is mem.current:
                self.chats_list.setCurrentItem(it)

    def _selected_chat(self):
        it = self.chats_list.currentItem()
        return self.ctl.mem.get(it.data(Qt.ItemDataRole.UserRole)) if it else None

    def _open_chat(self):
        c = self._selected_chat()
        if c:
            self.hide()
            self.ctl.mascot.open_chat(c["id"])

    def _new_chat(self):
        self.hide()
        self.ctl.mascot.new_chat()

    def _rename_chat(self):
        c = self._selected_chat()
        if not c:
            return
        title, ok = QInputDialog.getText(self, "Renomear chat", "Novo nome:", text=c["title"])
        if ok:
            self.ctl.mem.rename(c["id"], title)
            self._refresh_chats()

    def _delete_chat(self):
        c = self._selected_chat()
        yes = QMessageBox.StandardButton.Yes
        if c and QMessageBox.question(self, "Raposa IA", f"Apagar o chat \"{c['title']}\"?") == yes:
            if c is self.ctl.mem.current:
                self.ctl.mascot._cancel()
            self.ctl.mem.delete(c["id"])
            self._refresh_chats()

    def _page_mascots(self):
        w, l = self._page()
        l.addWidget(label("Escolha o mascote", "title"))
        l.addWidget(label("Cada um tem a sua aparência, o seu nome e a sua personalidade. "
                          "Depois de escolher, dá pra editar os dois nas configurações."))
        self.cards = {}
        for mid in mascots.MASCOTS:
            b = QPushButton()
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFixedHeight(126)
            b.setIconSize(QSize(sprite.CW * 3, sprite.CH * 3))
            b.clicked.connect(lambda _=False, m=mid: self._pick_mascot(m))
            self.cards[mid] = b
            l.addWidget(b)
        l.addWidget(button("Voltar", self._back))
        l.addStretch()
        return w

    def _open_mascots(self):
        for mid, b in self.cards.items():
            info = mascots.current(dict(self.cfg, mascot=mid))
            on = mid == self.cfg["mascot"]
            b.setText(f"  {info['label']}\n  {info['name']}" + ("\n  em uso" if on else ""))
            b.setStyleSheet("text-align: left; border: 2px solid %s;" % ("#f28c13" if on else "#2b3245"))
        self.fox.hide()
        self.stack.setCurrentIndex(5)
        self._animate()

    def _page_changed(self, i):
        self.fox.setVisible(i != 5)

    def _pick_mascot(self, mid):
        self.cfg["mascot"] = mid
        try:
            config.save(self.cfg)
        except OSError as e:
            QMessageBox.warning(self, "Raposa IA", f"Não consegui salvar: {e}")
        info = mascots.current(self.cfg)
        self.name_edit.setText(info["name"])
        self.pers.setPlainText(info["personality"])
        self.ctl.mascot_changed()
        self.ctl.show_mascot()
        self.main_msg.setText(f"Agora você está com {info['name']}!")
        self.stack.setCurrentIndex(2)

    def _refresh_model_label(self):
        p = self.cfg["provider"]
        self.model_lbl.setText(f"Conectado · {ai.PROVIDERS[p]['label']} · "
                               + (self.cfg["models"].get(p) or "sem modelo"))

    def _animate(self):
        self._t += 0.08
        blink = (self._t % 3.7) < 0.15
        if self.stack.currentIndex() == 5:
            for mid, b in self.cards.items():
                im = sprite.frame("idle", self._t, blink=blink, mascot=mid)
                b.setIcon(QIcon(QPixmap.fromImage(im.scaled(sprite.CW * 3, sprite.CH * 3))))
            return
        img = sprite.frame("idle", self._t, blink=blink, mascot=self.cfg["mascot"])
        self.fox.setPixmap(QPixmap.fromImage(img.scaled(sprite.CW * 4, sprite.CH * 4)))

    def _check_key(self):
        self.pending_provider = self.prov.currentData()
        ai.configure(self.url_edit.text())
        key = self.key_edit.text().strip() or self.cfg["keys"].get(self.pending_provider, "")
        if not key:
            self.key_msg.setText("Cole a API key primeiro.")
            return
        if not key.isascii() or any(c.isspace() for c in key):
            self.key_msg.setText("Essa key tem espaços ou caracteres inválidos.")
            return
        self.pending_key = key
        self.key_btn.setEnabled(False)
        self.key_btn.setText("Verificando…")
        self.key_msg.setText("")
        self.key_job.run(ai.list_models, self.pending_provider, key)

    def _key_checked(self, models, err):
        self.key_btn.setEnabled(True)
        self.key_btn.setText("Confirmar")
        self.main_msg.setText("")
        if err:
            self.key_msg.setText(err)
            self.stack.setCurrentIndex(0)
            return
        self.combo.clear()
        for mid, name in models:
            self.combo.addItem(f"{name}  ({mid})", mid)
        i = self.combo.findData(self.cfg["models"].get(self.pending_provider))
        self.combo.setCurrentIndex(max(i, 0))
        self.model_msg.setText("")
        self.stack.setCurrentIndex(1)

    def _check_model(self):
        self.model_btn.setEnabled(False)
        self.combo.setEnabled(False)
        self.model_btn.setText("Testando o modelo…")
        self.model_msg.setText("")
        self.model_job.run(ai.test_model, self.pending_provider, self.pending_key, self.combo.currentData())

    def _model_checked(self, _, err):
        self.model_btn.setEnabled(True)
        self.combo.setEnabled(True)
        self.model_btn.setText("Confirmar")
        if err:
            self.model_msg.setText(err)
            return
        self.cfg["provider"] = self.pending_provider
        if self.pending_provider == "freellm":
            self.cfg["freellm_url"] = ai.freellm.BASE
        self.cfg["keys"][self.pending_provider] = self.pending_key
        self.cfg["models"][self.pending_provider] = self.combo.currentData()
        config.save(self.cfg)
        self.key_edit.clear()
        self._refresh_model_label()
        self.main_msg.setText("Tudo pronto! Clique no mascote para conversar.")
        self.stack.setCurrentIndex(2)
        self.ctl.show_mascot()

    def _back(self):
        self.stack.setCurrentIndex(2 if config.ready(self.cfg) else 0)

    def _change_model(self):
        self.main_msg.setText("Buscando os modelos…")
        self.pending_provider = self.cfg["provider"]
        self.url_edit.setText(self.cfg["freellm_url"])
        ai.configure(self.cfg["freellm_url"])
        self.pending_key = self.cfg["keys"][self.pending_provider]
        self.prov.setCurrentIndex(self.prov.findData(self.pending_provider))
        self.key_job.run(ai.list_models, self.pending_provider, self.pending_key)

    def _change_key(self):
        self.key_msg.setText("")
        self.stack.setCurrentIndex(0)

    def _save(self):
        mid = mascots.current(self.cfg)["id"]
        self.cfg["mascots"][mid] = {
            "name": self.name_edit.text().strip() or mascots.MASCOTS[mid]["name"],
            "personality": self.pers.toPlainText().strip()}
        self.cfg["size"] = self.size.value()
        self.cfg["on_top"] = self.top.isChecked()
        try:
            config.save(self.cfg)
            config.set_autostart(self.auto.isChecked())
        except OSError as e:
            self.main_msg.setText(f"Não consegui salvar: {e}")
            return
        self.ctl.apply_settings()
        self.main_msg.setText("Salvo!")

    def showEvent(self, e):
        self._animate()
        self.timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def closeEvent(self, e):
        if self.ctl.quitting:       # "Sair": deixa fechar de verdade
            e.accept()
            return
        e.ignore()
        self.hide()
        self.ctl.notify_background()
