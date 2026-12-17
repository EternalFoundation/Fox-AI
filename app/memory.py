"""Memória persistente: histórico da conversa + fatos sobre o usuário."""
import json
import os
import re
import time
import uuid

import config

CHATS_FILE = config.DIR / "chats.json"
OLD_HISTORY_FILE = config.DIR / "historico.json"   # versão 1.1
NEW_TITLE = "Nova conversa"
FACTS_FILE = config.DIR / "memorias.json"
MAX_HISTORY = 200   # mensagens guardadas em disco
MAX_FACTS = 100
MAX_FACT_LEN = 300

_TAG = re.compile(r"<(memoria|esquecer)>(.*?)</\1>", re.S)
_OPEN = ("<memoria>", "<esquecer>")


def _read(path):
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _write(path, data):
    config.DIR.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def visible(raw):
    """Texto para mostrar: sem as tags de memória, nem uma tag pela metade."""
    text = _TAG.sub("", raw)
    for i, ch in enumerate(text):
        if ch == "<" and any(t.startswith(text[i:]) or text.startswith(t, i) for t in _OPEN):
            text = text[:i]
            break
    return text.rstrip()


def _messages(data):
    return [m for m in data if isinstance(m, dict) and "role" in m and "parts" in m] \
        if isinstance(data, list) else []


class Memory:
    def __init__(self, cfg):
        self.cfg = cfg
        self.facts = [x for x in _read(FACTS_FILE) if isinstance(x, str) and x.strip()]
        self.on_change = lambda: None
        self.chats = []
        if cfg["save_history"]:
            for c in _read(CHATS_FILE):
                if isinstance(c, dict) and c.get("id"):
                    self.chats.append({"id": str(c["id"]), "title": str(c.get("title") or NEW_TITLE),
                                       "updated": float(c.get("updated") or 0),
                                       "history": _messages(c.get("history"))})
            old = _messages(_read(OLD_HISTORY_FILE))
            if old and not CHATS_FILE.exists():
                self.chats.append({"id": uuid.uuid4().hex, "title": "Conversa anterior",
                                   "updated": time.time(), "history": old})
                if self.save_history():
                    OLD_HISTORY_FILE.unlink(missing_ok=True)
        self._sort()
        if not self.chats:
            self.chats.append(self._empty())
        self.current = self.chats[0]

    @staticmethod
    def _empty():
        return {"id": uuid.uuid4().hex, "title": NEW_TITLE, "updated": time.time(), "history": []}

    def _sort(self):
        self.chats.sort(key=lambda c: c["updated"], reverse=True)

    @property
    def history(self):
        return self.current["history"]

    def get(self, chat_id):
        return next((c for c in self.chats if c["id"] == chat_id), None)

    def new_chat(self):
        empty = next((c for c in self.chats if not c["history"] and c["title"] == NEW_TITLE), None)
        self.current = empty or self._empty()
        if not empty:
            self.chats.insert(0, self.current)
            self.save_history()

    def select(self, chat_id):
        self.current = self.get(chat_id) or self.current

    def rename(self, chat_id, title):
        c, title = self.get(chat_id), " ".join(title.split())[:80]
        if c and title:
            c["title"] = title
            self.save_history()

    def delete(self, chat_id):
        self.chats = [c for c in self.chats if c["id"] != chat_id]
        if not self.chats:
            self.chats.append(self._empty())
        if self.current["id"] == chat_id:
            self.current = self.chats[0]
        self.save_history()

    def add_turn(self, user_parts, answer):
        kept = [p if "text" in p else {"text": "[o usuário enviou um arquivo aqui]"} for p in user_parts]
        c = self.current
        if c["title"] == NEW_TITLE and not c["history"]:
            voice = any(p.get("inlineData", {}).get("mimeType", "").startswith("audio") for p in user_parts)
            text = " ".join(user_parts[-1].get("text", "").split())
            c["title"] = "Conversa por voz" if voice else (text[:42] or NEW_TITLE)
        c["history"] += [{"role": "user", "parts": kept},
                         {"role": "model", "parts": [{"text": answer}]}]
        del c["history"][:-MAX_HISTORY]
        c["updated"] = time.time()
        self._sort()
        self.save_history()

    def save_history(self):
        try:
            if self.cfg["save_history"]:
                _write(CHATS_FILE, self.chats)
            else:
                CHATS_FILE.unlink(missing_ok=True)
                OLD_HISTORY_FILE.unlink(missing_ok=True)
            return True
        except OSError as e:
            print("não consegui salvar o histórico:", e)
            return False

    def clear_history(self):
        self.chats = [self._empty()]
        self.current = self.chats[0]
        self.save_history()

    def add_fact(self, text):
        text = " ".join(text.split())[:MAX_FACT_LEN]
        if not text or text.casefold() in (f.casefold() for f in self.facts):
            return
        self.facts.append(text)
        del self.facts[:-MAX_FACTS]
        self._save_facts()

    def remove_facts(self, texts):
        self.facts = [f for f in self.facts if f not in texts]
        self._save_facts()

    def _save_facts(self):
        try:
            _write(FACTS_FILE, self.facts)
        except OSError as e:
            print("não consegui salvar as memórias:", e)
        self.on_change()

    def prompt(self, snapshot):
        if not self.cfg["use_facts"]:
            return ""
        lines = "\n".join(f"{i}. {f}" for i, f in enumerate(snapshot, 1)) or "(nenhuma ainda)"
        return ("\n\nVocê tem memória de longo prazo. O que você já sabe sobre o usuário:\n" + lines +
                "\n\nQuando o usuário contar algo duradouro sobre ele (nome, gostos, trabalho, projetos, "
                "preferências) ou pedir para você lembrar de algo, acrescente no FIM da resposta "
                "<memoria>fato curto</memoria>, uma tag por fato. Se uma memória ficou errada ou o usuário "
                "pedir para esquecer, acrescente <esquecer>número</esquecer> com o número da lista. "
                "Não repita o que já está na lista, não guarde senhas ou chaves, e não comente sobre as tags.")

    def apply(self, raw, snapshot):
        """Executa as tags da resposta. snapshot é a lista numerada que o modelo viu."""
        if not self.cfg["use_facts"]:
            return
        forget, new = [], []
        for kind, body in _TAG.findall(raw):
            if kind == "memoria":
                new.append(body)
            elif body.strip().isdecimal() and 0 < int(body) <= len(snapshot):
                forget.append(snapshot[int(body) - 1])
        if forget:
            self.remove_facts(forget)
        for f in new:
            self.add_fact(f)
