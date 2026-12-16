"""Recorde da arena em um arquivo local fora da pasta do jogo."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import NamedTemporaryFile

from .contracts import CONTRACTS, LEGACY_CONTRACT_BOARDS, ContractProgress
from .incursion import CONTRACT_BY_KEY, IncursionBoard


def format_duration(centiseconds):
    minutes, remainder = divmod(centiseconds, 6000)
    seconds, fraction = divmod(remainder, 100)
    return f"{minutes:02d}:{seconds:02d},{fraction:02d}"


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


def load_unlock(path):
    try:
        return json.loads(path.read_text(encoding="utf-8")) is True
    except (OSError, ValueError, RecursionError):
        return False


load_cooling_reward = load_unlock


def load_rail_splits(path):
    try:
        values = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}
    if not isinstance(values, dict):
        return {}
    return {key: value for key, value in values.items()
            if type(value) is int and 0 < value <= 100_000_000}


def load_stage_times(path):
    try:
        if path.is_file():
            with closing(sqlite3.connect(path)) as db:
                rows = db.execute("SELECT stage, best FROM stage_times WHERE typeof(best) = 'integer' AND best > 0")
                return dict(rows)
    except (OSError, sqlite3.Error):
        pass
    return {}


def load_stage_trail(path, stage, width, height):
    if not path.is_file():
        return {}
    try:
        with closing(sqlite3.connect(path)) as db:
            rows = db.execute(
                "SELECT ax, ay, bx, by, crossings FROM stage_trails "
                "JOIN stage_times USING (stage, best) WHERE stage = ?", (stage,))
            trail = {}
            for ax, ay, bx, by, crossings in rows:
                if (all(type(v) is int for v in (ax, ay, bx, by, crossings))
                        and 0 <= ax < width and 0 <= bx < width and 0 <= ay < height and 0 <= by < height
                        and max(abs(bx - ax), abs(by - ay)) == 1 and 1 <= crossings <= 3):
                    trail[((ax, ay), (bx, by))] = crossings
            return trail
    except (OSError, sqlite3.Error):
        return {}


def save_stage_time(path, stage, centiseconds, trail=None):
    """Devolve o recorde atualizado e o anterior na mesma transação."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS stage_times "
                       "(stage TEXT PRIMARY KEY, best INTEGER NOT NULL CHECK(best > 0))")
            row = db.execute("SELECT best FROM stage_times WHERE stage = ?", (stage,)).fetchone()
            previous = row[0] if row else None
            if previous is None or centiseconds < previous:
                db.execute("INSERT OR REPLACE INTO stage_times (stage, best) VALUES (?, ?)", (stage, centiseconds))
                db.execute("CREATE TABLE IF NOT EXISTS stage_trails "
                           "(stage TEXT, best INTEGER, ax INTEGER, ay INTEGER, bx INTEGER, by INTEGER, "
                           "crossings INTEGER, PRIMARY KEY (stage, ax, ay, bx, by))")
                db.execute("DELETE FROM stage_trails WHERE stage = ?", (stage,))
                if trail:
                    db.executemany("INSERT INTO stage_trails VALUES (?, ?, ?, ?, ?, ?, ?)",
                                   ((stage, centiseconds, *a, *b, count) for (a, b), count in trail.items()))
                return centiseconds, previous
            return previous, previous
    except (OSError, sqlite3.Error):
        return None


def incursion_keys(values):
    if not isinstance(values, list):
        return ()
    return tuple(key for key in values if isinstance(key, str) and key in CONTRACT_BY_KEY)


def load_incursion_board(path):
    default = IncursionBoard()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return default
    if isinstance(data, list):
        medals = frozenset(incursion_keys(data))
        return IncursionBoard(default.active, medals.intersection(default.active), medals)
    if not isinstance(data, dict):
        return default
    medals = frozenset(incursion_keys(data.get("medals")))
    active = incursion_keys(data.get("active"))
    if len(active) != len(default.active) or len(set(active)) != len(active):
        return default._replace(completed=medals.intersection(default.active), medals=medals)
    completed = frozenset(incursion_keys(data.get("completed"))).intersection(active)
    return IncursionBoard(active, completed, medals | completed)


def load_incursion_pin(path, board):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if isinstance(data, dict) and data.get("active") == list(board.active):
        key = data.get("key")
        if key in board.active and key not in board.completed:
            return key
    return None


def load_incursion_medals(path):
    return set(load_incursion_board(path).medals)


def save_incursion_board(path, board):
    return write_json(path, {"active": board.active, "completed": sorted(board.completed),
                             "medals": sorted(board.medals)})


def load_contracts(path):
    return set(load_contract_progress(path).badges)


def load_contract_progress(path):
    defaults = ContractProgress()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return defaults
    if isinstance(data, list):
        data = {"badges": data}
    if not isinstance(data, dict):
        return defaults
    board = data.get("board", 0)
    if type(board) is not int or board < 0:
        board = 0
    badges = frozenset(contract_keys(data.get("badges")))
    if "active" not in data:
        board = board if board < len(LEGACY_CONTRACT_BOARDS) else 0
        active = LEGACY_CONTRACT_BOARDS[board]
        return ContractProgress(board, active, badges.intersection(active), badges)
    active = contract_keys(data["active"])
    if len(active) != len(defaults.active) or len(set(active)) != len(active):
        return defaults._replace(badges=badges)
    completed = frozenset(contract_keys(data.get("completed"))).intersection(active)
    return ContractProgress(board, active, completed, badges | completed)


def contract_keys(values):
    if not isinstance(values, list):
        return ()
    return tuple(key for key in values if isinstance(key, str) and key in CONTRACTS)


def save_contracts(path, progress):
    return write_json(path, {
        "board": progress.board,
        "active": progress.active,
        "completed": sorted(progress.completed),
        "badges": sorted(progress.badges),
    })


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
