"""Recorde da arena em um arquivo local fora da pasta do jogo."""

import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from .contracts import CONTRACT_BOARDS, CONTRACTS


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
    return write_json(path, {"waves": record[0], "score": record[1]})


def load_contracts(path):
    return load_contract_progress(path)[1]


def load_contract_progress(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return 0, set()
    if isinstance(data, dict):
        board, badges = data.get("board"), data.get("badges")
    else:
        board, badges = 0, data
    if type(board) is not int or not 0 <= board < len(CONTRACT_BOARDS):
        board = 0
    if not isinstance(badges, list):
        return 0, set()
    return board, {key for key in badges if isinstance(key, str) and key in CONTRACTS}


def save_contracts(path, contracts, board=0):
    return write_json(path, {"board": board, "badges": sorted(contracts)})


def write_json(path, data):
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                prefix=".overshoot-", delete=False) as file:
            temporary = Path(file.name)
            json.dump(data, file)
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
