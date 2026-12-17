import json
import os
import sys
from pathlib import Path

DIR = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "raposa-ia"
FILE = DIR / "config.json"
AUTOSTART = DIR.parent / "autostart" / "raposa-ia.desktop"

DEFAULTS = {"provider": "gemini", "keys": {}, "models": {}, "mascot": "fox", "mascots": {},
            "freellm_url": "http://localhost:3001/v1",
            "size": 5, "on_top": True, "pos": None, "save_history": True, "use_facts": True}


def load():
    cfg = dict(DEFAULTS, keys={}, models={}, mascots={})
    try:
        cfg.update(json.loads(FILE.read_text()))
    except (OSError, ValueError):
        pass
    # configurações das versões até a 1.2
    if "api_key" in cfg:
        key, model = cfg.pop("api_key"), cfg.pop("model", "")
        if key:
            cfg["keys"].setdefault("gemini", key)
            cfg["models"].setdefault("gemini", model)
    old = {k: cfg.pop(k) for k in ("name", "personality") if k in cfg}
    if old:
        cfg["mascots"].setdefault("fox", old)
    return cfg


def ready(cfg):
    p = cfg["provider"]
    return bool(cfg["keys"].get(p) and cfg["models"].get(p))


def save(cfg):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = FILE.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    os.replace(tmp, FILE)


def set_autostart(on):
    if on:
        AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
        main = Path(__file__).resolve().parent / "main.py"
        AUTOSTART.write_text(
            "[Desktop Entry]\nType=Application\nName=Raposa IA\nIcon=raposa-ia\n"
            f'Exec="{sys.executable}" "{main}" --background\n')
    else:
        AUTOSTART.unlink(missing_ok=True)
