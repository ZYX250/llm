"""
feedback.py — 点赞/踩反馈持久化（P1-4）

追加写 feedback.jsonl；同 target 覆盖最新值（幂等）。当前已实现：
- 持久化与汇总查询（POST/GET /search/feedback）

尚未接入、列为后续工作：
- 检索/推荐排序加权
- idea「谁解决/仍开放」状态判定
- rerank 训练/校准

所有函数接受可选 path（默认 papers/feedback.jsonl），便于测试用 tmp_path。
"""
import json
import os

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "papers", "feedback.jsonl")


def load_feedback(path=None):
    p = path or DEFAULT_PATH
    rows = {}
    if os.path.exists(p):
        try:
            with open(p, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    d = json.loads(line)
                    rows[d.get("target")] = d
        except Exception:
            pass
    return rows


def save(rows, path=None):
    p = path or DEFAULT_PATH
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        for d in rows.values():
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    os.replace(tmp, p)


def record_feedback(target, value, reason="", path=None):
    value = 1 if value > 0 else -1
    rows = load_feedback(path)
    rows[target] = {"target": target, "value": value, "reason": reason}
    save(rows, path)
    return rows[target]


def score_for(target, path=None):
    r = load_feedback(path).get(target)
    return r.get("value", 0) if r else 0


def summary(path=None):
    rows = load_feedback(path)
    likes = sum(1 for r in rows.values() if r.get("value", 0) > 0)
    dislikes = sum(1 for r in rows.values() if r.get("value", 0) < 0)
    return {"likes": likes, "dislikes": dislikes, "total": len(rows)}
