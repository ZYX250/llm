"""
tracker.py — arXiv 领域定时追踪（topics + 新论文收件箱）

- topics / seen / feed 落盘到 papers/tracking.json（由 main.py 注入数据目录）；
- 后台守护线程按 ARXIV_TRACK_INTERVAL_HOURS（默认 24 小时）定时刷新，
  ARXIV_TRACK_ENABLED=0 可关闭，ARXIV_TRACK_INITIAL_DELAY 控制首次刷新延迟；
- refresh(searcher=...) 支持注入检索函数，便于离线测试。
"""
import json
import os
import threading
import time

import arxiv_engine

DATA_DIR = None
_STATE_LOCK = threading.Lock()
_STOP = threading.Event()
_THREAD = None


def set_tracker_dir(path):
    global DATA_DIR
    DATA_DIR = str(path) if path else None


def _state_path():
    base = DATA_DIR or os.path.join(os.path.dirname(os.path.abspath(__file__)), "papers")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "tracking.json")


def _empty():
    return {"topics": [], "seen": [], "feed": [], "updated_at": ""}


def load_state():
    p = _state_path()
    if not os.path.exists(p):
        return _empty()
    try:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return _empty()
        state = _empty()
        for k in state:
            if k in data:
                state[k] = data[k]
        return state
    except Exception:
        return _empty()


def _save(state):
    with _STATE_LOCK:
        try:
            with open(_state_path(), "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=1)
        except Exception as e:
            print("[追踪] 保存失败：", e)


def _clean_topic(t):
    return {
        "name": (t.get("name") or "").strip()[:80],
        "query": (t.get("query") or "").strip()[:300],
        "added_at": t.get("added_at") or time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def add_topic(name, query):
    name, query = (name or "").strip(), (query or "").strip()
    if not query:
        return {"ok": False, "msg": "缺少追踪关键词"}
    state = load_state()
    if any(t.get("query", "").lower() == query.lower() for t in state["topics"]):
        return {"ok": False, "msg": "该追踪主题已存在"}
    state["topics"].append(_clean_topic({"name": name or query[:40], "query": query}))
    _save(state)
    return {"ok": True, "topics": state["topics"]}


def remove_topic(name_or_index):
    state = load_state()
    before = len(state["topics"])
    s = str(name_or_index)
    state["topics"] = [
        t for i, t in enumerate(state["topics"])
        if not (t.get("name") == s or str(i) == s)
    ]
    if len(state["topics"]) == before:
        return {"ok": False, "msg": "未找到该追踪主题"}
    _save(state)
    return {"ok": True, "topics": state["topics"]}


def _key(it):
    return (it.get("url") or it.get("title") or "").strip().lower()


def refresh(max_per_topic=5, searcher=None, sort_by="submittedDate"):
    """刷新所有追踪主题：新出现的条目进入 feed，重复条目不再收录。"""
    state = load_state()
    topics = state["topics"]
    if not topics:
        return {"ok": True, "new_items": [], "feed": state["feed"], "topics": []}
    search = searcher or arxiv_engine.search
    seen = set(state.get("seen") or [])
    new_items = []
    errors = []
    for t in topics:
        try:
            items = search(t["query"], max_results=max_per_topic, sort_by=sort_by) or []
        except Exception as e:
            errors.append({"topic": t.get("name"), "error": str(e)})
            continue
        for it in items:
            k = _key(it)
            if not k or k in seen:
                continue
            seen.add(k)
            rec = dict(it)
            rec.update({"topic": t.get("name"),
                        "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S")})
            new_items.append(rec)
    state["seen"] = list(seen)[-2000:]
    # 最新抓到的放在最前，feed 总量封顶 200
    state["feed"] = (list(reversed(new_items)) + list(state.get("feed") or []))[:200]
    state["updated_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    _save(state)
    return {"ok": True, "new_items": new_items, "feed": state["feed"],
            "topics": topics, "errors": errors}


def start_scheduler(interval_seconds=None):
    global _THREAD
    if os.getenv("ARXIV_TRACK_ENABLED", "1").strip() in ("0", "false", "False"):
        return None
    if _THREAD and _THREAD.is_alive():
        return _THREAD
    if interval_seconds is None:
        try:
            interval_seconds = float(os.getenv("ARXIV_TRACK_INTERVAL_HOURS", "24")) * 3600
        except ValueError:
            interval_seconds = 86400.0
    try:
        initial = float(os.getenv("ARXIV_TRACK_INITIAL_DELAY", "60"))
    except ValueError:
        initial = 60.0

    def loop():
        _STOP.wait(max(1.0, initial))
        while not _STOP.is_set():
            try:
                refresh()
            except Exception as e:
                print("[追踪] 定时刷新失败：", e)
            _STOP.wait(max(60.0, interval_seconds))

    _THREAD = threading.Thread(target=loop, name="arxiv-tracker", daemon=True)
    _THREAD.start()
    return _THREAD


def stop_scheduler():
    _STOP.set()
