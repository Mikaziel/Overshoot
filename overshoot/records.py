"""Recorde da arena em um arquivo local fora da pasta do jogo."""

import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def record_path():
    if sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "Overshoot" / "incursion.json"


def load_record(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        waves, score = data["waves"], data["score"]
        if type(waves) is int and type(score) is int and min(waves, score) >= 0:
            return waves, score
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return 0, 0


def save_record(path, record):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                prefix=".incursion-", delete=False) as file:
            temporary = Path(file.name)
            json.dump({"waves": record[0], "score": record[1]}, file)
        os.replace(temporary, path)
        return True
    except OSError:
        return False
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
