"""QPort command runtime. Each handler runs in one SQLite transaction."""
import importlib.util
import json
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Context:
    user: str
    room: str
    commands: dict
    state: dict


class Engine:
    def __init__(self, database=":memory:", folder=None):
        self.lock = threading.Lock()
        self.db = sqlite3.connect(database, check_same_thread=False)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS settings(cmd TEXT PRIMARY KEY, enabled INTEGER);
            CREATE TABLE IF NOT EXISTS storage(room TEXT, cmd TEXT, data TEXT,
                                               PRIMARY KEY(room, cmd));
            CREATE TABLE IF NOT EXISTS seen(id TEXT PRIMARY KEY, ts INTEGER);
        """)
        self.plugins = {}
        self.aliases = {}
        self.errors = {}
        self.counts = {}
        for path in sorted((folder or Path(__file__).with_name("plugins")).glob("*.py")):
            if path.name.startswith("_"):
                continue
            try:
                spec = importlib.util.spec_from_file_location(path.stem, path)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                cmd = mod.command
                if not re.fullmatch(r"[a-z][a-z0-9_]{0,23}", cmd) or cmd in self.plugins:
                    raise ValueError("Invalid or duplicate command")
                if not callable(mod.handle) or not isinstance(mod.description, str):
                    raise TypeError()
                alias = getattr(mod, "alias", "")
                if alias:
                    if not re.fullmatch(r"[一-鿿]{1,12}", alias) or alias in self.aliases:
                        raise ValueError("Invalid or duplicate Chinese alias")
                    self.aliases[alias] = cmd
                self.plugins[cmd] = mod
                self.counts[cmd] = 0
            except Exception as exc:
                self.errors[path.name] = type(exc).__name__
        self.enabled = {**dict.fromkeys(self.plugins, True),
                        **dict(self.db.execute("SELECT * FROM settings"))}

    def toggle(self, cmd, value):
        with self.lock:
            if cmd not in self.plugins or type(value) is not bool:
                raise ValueError()
            with self.db:
                self.db.execute("REPLACE INTO settings VALUES(?,?)", (cmd, value))
            self.enabled[cmd] = value

    def status(self):
        with self.lock:
            return dict(plugins=[dict(cmd=k, alias=getattr(m, "alias", ""), description=m.description,
                                      enabled=bool(self.enabled[k]), calls=self.counts[k])
                                 for k, m in self.plugins.items()], errors=self.errors.copy())

    def run(self, text, user, room, event_id=None):
        if not isinstance(text, str) or len(text) > 1000 or not text.startswith(("/", "／")):
            return
        parts = text[1:].split(maxsplit=1)
        if not parts:
            return
        cmd = self.aliases.get(parts[0], parts[0].lower())
        with self.lock:
            if cmd not in self.plugins or not self.enabled[cmd]:
                return
            try:
                with self.db:
                    if event_id:
                        now = int(time.time())
                        self.db.execute("DELETE FROM seen WHERE ts < ?", (now - 600,))
                        if not self.db.execute("INSERT OR IGNORE INTO seen VALUES(?,?)",
                                               (event_id, now)).rowcount:
                            return
                    row = self.db.execute("SELECT data FROM storage WHERE room=? AND cmd=?",
                                          (room, cmd)).fetchone()
                    commands = {}
                    for k, m in self.plugins.items():
                        if self.enabled[k]:
                            alias = getattr(m, "alias", "")
                            commands[k] = (f"/{alias}  " if alias else "") + m.description
                    ctx = Context(user, room, commands, json.loads(row[0]) if row else {})
                    reply = self.plugins[cmd].handle(ctx, parts[1].strip() if len(parts)>1 else "")
                    if not isinstance(reply, str) or not reply.strip() or len(reply)>2000:
                        raise ValueError()
                    if ctx.state or row:
                        self.db.execute("REPLACE INTO storage VALUES(?,?,?)",
                                        (room, cmd, json.dumps(ctx.state)))
                self.counts[cmd] += 1
                return reply
            except Exception as exc:
                self.errors["/"+cmd] = type(exc).__name__
                return "插件执行失败，请检查管理台。"

    def event(self, e):
        if not isinstance(e, dict) or e.get("post_type") != "message":
            return {}
        kind = e.get("message_type")
        if kind not in ("private", "group"):
            return {}
        bot, user, mid = (e.get(k) for k in ("self_id", "user_id", "message_id"))
        target = e.get("group_id") if kind == "group" else user
        if any(type(v) is not int for v in (bot, user, mid, target)) or bot == user:
            return {}
        msg = e.get("message")
        if isinstance(msg, list):
            chunks = []
            for seg in msg:
                if not isinstance(seg, dict) or seg.get("type") != "text":
                    return {}
                data = seg.get("data")
                if not isinstance(data, dict) or not isinstance(data.get("text"), str):
                    return {}
                chunks.append(data["text"])
            msg = "".join(chunks)
        room = f"{bot}:{kind}:{target}"
        reply = self.run(msg, str(user), room, f"{room}:{user}:{mid}")
        return dict(reply=reply, auto_escape=True, at_sender=False) if reply else {}
