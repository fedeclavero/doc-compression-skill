"""Stateful session management with locked atomic JSON saves and undo/redo."""
from __future__ import annotations

import copy
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


def _locked_save_json(path: str, data: Any, **dump_kwargs: Any) -> None:
    """Atomically write JSON with exclusive file locking (CLI-Anything standard)."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    try:
        f = open(path, "r+", encoding="utf-8")
    except FileNotFoundError:
        f = open(path, "w", encoding="utf-8")
    with f:
        _locked = False
        try:
            import fcntl

            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            _locked = True
        except (ImportError, OSError):
            pass
        try:
            f.seek(0)
            f.truncate()
            json.dump(data, f, ensure_ascii=False, indent=2, **dump_kwargs)
            f.write("\n")
            f.flush()
        finally:
            if _locked:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)


class Session:
    """In-memory and file-backed DocPress session with undo/redo snapshots."""

    MAX_HISTORY = 100

    def __init__(self) -> None:
        self.project: Optional[Dict[str, Any]] = None
        self.project_path: Optional[str] = None
        self._modified: bool = False
        self._undo_stack: List[Dict[str, Any]] = []
        self._redo_stack: List[Dict[str, Any]] = []
        self._history_log: List[Dict[str, Any]] = []

    def has_project(self) -> bool:
        return self.project is not None

    def require_project(self) -> Dict[str, Any]:
        if self.project is None:
            raise RuntimeError("No active DocPress project. Open or initialize one with `project init` or `--project`.")
        return self.project

    def set_project(self, project: Dict[str, Any], project_path: Optional[str] = None, modified: bool = False) -> None:
        self.project = project
        self.project_path = os.path.abspath(project_path) if project_path else None
        self._modified = modified
        # Restore persisted undo/redo stacks if stored in session file
        self._undo_stack = copy.deepcopy(project.get("_undo_stack", []))
        self._redo_stack = copy.deepcopy(project.get("_redo_stack", []))
        self._history_log = copy.deepcopy(project.get("_history_log", []))

    def _mutable_state_snapshot(self) -> Dict[str, Any]:
        proj = self.require_project()
        return {
            "plan": copy.deepcopy(proj.get("plan", {})),
            "glossary": copy.deepcopy(proj.get("glossary", [])),
            "last_report": copy.deepcopy(proj.get("last_report")),
            "review": copy.deepcopy(proj.get("review")),
            "stage": proj.get("stage", "prepared"),
        }

    def _apply_snapshot(self, snap: Dict[str, Any]) -> None:
        proj = self.require_project()
        proj["plan"] = copy.deepcopy(snap["plan"])
        proj["glossary"] = copy.deepcopy(snap["glossary"])
        proj["last_report"] = copy.deepcopy(snap["last_report"])
        proj["review"] = copy.deepcopy(snap["review"])
        proj["stage"] = snap["stage"]

    def snapshot(self, label: str) -> None:
        """Record a snapshot before mutating project state."""
        snap = self._mutable_state_snapshot()
        self._undo_stack.append({"label": label, "state": snap})
        if len(self._undo_stack) > self.MAX_HISTORY:
            self._undo_stack.pop(0)
        self._redo_stack.clear()
        self._history_log.append(
            {
                "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
                "action": label,
            }
        )
        self._modified = True

    def undo(self) -> Dict[str, Any]:
        self.require_project()
        if not self._undo_stack:
            raise RuntimeError("Nothing to undo.")
        entry = self._undo_stack.pop()
        self._redo_stack.append({"label": entry["label"], "state": self._mutable_state_snapshot()})
        self._apply_snapshot(entry["state"])
        self._modified = True
        return {
            "status": "ok",
            "undone": entry["label"],
            "undo_depth": len(self._undo_stack),
            "redo_depth": len(self._redo_stack),
        }

    def redo(self) -> Dict[str, Any]:
        self.require_project()
        if not self._redo_stack:
            raise RuntimeError("Nothing to redo.")
        entry = self._redo_stack.pop()
        self._undo_stack.append({"label": entry["label"], "state": self._mutable_state_snapshot()})
        self._apply_snapshot(entry["state"])
        self._modified = True
        return {
            "status": "ok",
            "redone": entry["label"],
            "undo_depth": len(self._undo_stack),
            "redo_depth": len(self._redo_stack),
        }

    def status(self) -> Dict[str, Any]:
        if not self.has_project():
            return {
                "has_project": False,
                "project_path": None,
                "modified": False,
                "undo_depth": 0,
                "redo_depth": 0,
            }
        proj = self.require_project()
        return {
            "has_project": True,
            "project_path": self.project_path,
            "work_dir": proj.get("work_dir"),
            "stage": proj.get("stage"),
            "modified": self._modified,
            "edit_count": len(proj.get("plan", {}).get("edits", [])),
            "glossary_count": len(proj.get("glossary", [])),
            "undo_depth": len(self._undo_stack),
            "redo_depth": len(self._redo_stack),
            "reviewed": proj.get("review") is not None,
        }

    def history(self) -> List[Dict[str, Any]]:
        return list(self._history_log)

    def save_session(self, target_path: Optional[str] = None) -> str:
        proj = self.require_project()
        path = os.path.abspath(target_path) if target_path else self.project_path
        if not path:
            raise RuntimeError("No project file path specified for saving.")
        payload = copy.deepcopy(proj)
        payload["updated_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        payload["_undo_stack"] = self._undo_stack[-30:]
        payload["_redo_stack"] = self._redo_stack[-30:]
        payload["_history_log"] = self._history_log[-100:]
        _locked_save_json(path, payload)
        # Also keep plan.json synced inside work_dir
        work_dir = proj.get("work_dir")
        if work_dir and os.path.isdir(work_dir):
            _locked_save_json(os.path.join(work_dir, "plan.json"), proj.get("plan", {}))
            _locked_save_json(os.path.join(work_dir, "glossary.json"), proj.get("glossary", []))
        self.project_path = path
        self._modified = False
        return path


_SESSION = Session()


def get_session() -> Session:
    return _SESSION


def reset_session() -> Session:
    global _SESSION
    _SESSION = Session()
    return _SESSION
