"""
github_engine.py — GitHub 开源复现性真实校验

与早期「只在摘要里用正则找链接」不同，这里直接调用 GitHub REST API：
- 校验仓库是否存在，返回 stars / forks / license / 最近推送时间 / 是否归档；
- 对摘要没给出链接的论文，可按标题检索候选仓库（受 GitHub 限流约束，默认只查少量）；
- 所有失败（网络、限流、403）都优雅降级，不影响 arXiv 检索主链路。

配置：可选环境变量 GITHUB_TOKEN（提高限额）、GITHUB_CACHE_TTL（默认 3600 秒）。
"""
import os
import re
import threading
import time

import requests

GITHUB_API = "https://api.github.com"
TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
CACHE_TTL = int(os.getenv("GITHUB_CACHE_TTL", "3600"))
REPO_RE = re.compile(r"https?://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)")
_CACHE = {}
_LOCK = threading.Lock()


def _headers():
    h = {"Accept": "application/vnd.github+json",
         "User-Agent": "ResearchAssistant/1.0 (+https://github.com/ZYX250/llm)"}
    if TOKEN:
        h["Authorization"] = "Bearer " + TOKEN
    return h


def _cache_get(key):
    with _LOCK:
        hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    return None


def _cache_put(key, value):
    with _LOCK:
        _CACHE[key] = (time.time(), value)


def parse_repo(url_or_slug):
    """支持完整 URL、带 .git 后缀、或 owner/repo 简写；解析失败返回 ("","")。"""
    text = (url_or_slug or "").strip()
    m = REPO_RE.search(text)
    if m:
        return m.group(1), m.group(2).removesuffix(".git")
    m = re.match(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$", text)
    if m:
        return m.group(1), m.group(2).removesuffix(".git")
    return "", ""


def check_repo(url_or_slug, timeout=(4, 8)):
    """调用 GitHub API 校验仓库；返回统一结构，网络/限流错误不抛异常。"""
    owner, repo = parse_repo(url_or_slug)
    if not owner:
        return {"ok": False, "exists": False, "error": "不是合法的 GitHub 仓库地址"}
    key = ("repo", owner.lower(), repo.lower())
    cached = _cache_get(key)
    if cached is not None:
        return cached
    full = f"{owner}/{repo}"
    try:
        r = requests.get(f"{GITHUB_API}/repos/{owner}/{repo}", headers=_headers(), timeout=timeout)
        if r.status_code == 404:
            out = {"ok": True, "exists": False, "repo": full,
                   "url": f"https://github.com/{full}", "error": "仓库不存在或已删除"}
        elif r.status_code in (403, 429):
            out = {"ok": False, "exists": False, "repo": full,
                   "error": "GitHub API 限流或拒绝访问（可配置 GITHUB_TOKEN）"}
        elif r.status_code != 200:
            out = {"ok": False, "exists": False, "repo": full,
                   "error": f"GitHub HTTP {r.status_code}"}
        else:
            d = r.json() or {}
            lic = d.get("license") or {}
            out = {
                "ok": True,
                "exists": True,
                "repo": d.get("full_name") or full,
                "url": d.get("html_url") or f"https://github.com/{full}",
                "description": d.get("description") or "",
                "stars": int(d.get("stargazers_count") or 0),
                "forks": int(d.get("forks_count") or 0),
                "language": d.get("language") or "",
                "license": lic.get("spdx_id") or lic.get("name") or "",
                "pushed_at": d.get("pushed_at") or "",
                "created_at": d.get("created_at") or "",
                "archived": bool(d.get("archived")),
                "open_issues": int(d.get("open_issues_count") or 0),
                "reproducible": not bool(d.get("archived")),
            }
        _cache_put(key, out)
        return out
    except Exception as e:  # 网络异常：降级为「暂不可用」而不是 500
        return {"ok": False, "exists": False, "repo": full, "error": f"GitHub 请求失败：{e}"}


def search_repos(title, limit=3, timeout=(4, 10)):
    """按论文标题在 GitHub 搜索候选仓库（按 stars 倒序）。失败返回空列表。"""
    q = (title or "").strip()
    if not q:
        return []
    limit = max(1, min(int(limit), 5))
    key = ("search", q.lower(), limit)
    cached = _cache_get(key)
    if cached is not None:
        return cached
    try:
        r = requests.get(
            f"{GITHUB_API}/search/repositories",
            params={"q": q, "sort": "stars", "order": "desc", "per_page": limit},
            headers=_headers(), timeout=timeout,
        )
        if r.status_code != 200:
            return []
        items = []
        for d in (r.json() or {}).get("items", [])[:limit]:
            lic = d.get("license") or {}
            items.append({
                "ok": True, "exists": True, "source": "title_search",
                "repo": d.get("full_name") or "",
                "url": d.get("html_url") or "",
                "description": d.get("description") or "",
                "stars": int(d.get("stargazers_count") or 0),
                "forks": int(d.get("forks_count") or 0),
                "language": d.get("language") or "",
                "license": lic.get("spdx_id") or "",
                "pushed_at": d.get("pushed_at") or "",
                "archived": bool(d.get("archived")),
                "reproducible": not bool(d.get("archived")),
            })
        _cache_put(key, items)
        return items
    except Exception:
        return []


def enrich_items(items, max_title_checks=2, max_repo_checks=3):
    """给 arXiv 检索结果补 GitHub 真实校验信息。

    - 摘要里已有 github 链接：调用 check_repo（最多 max_repo_checks 次，控制超时/限额）；
    - 没有链接：最多对前 max_title_checks 条按标题搜索候选仓库。
    """
    out = []
    title_checks = 0
    repo_checks = 0
    for it in items or []:
        item = dict(it)
        metas = []
        unavailable = False
        if it.get("github"):
            if repo_checks >= max_repo_checks:
                unavailable = True
            else:
                repo_checks += 1
                m = check_repo(it["github"])
                if m.get("ok") and m.get("exists"):
                    metas.append({**m, "source": "abstract_link"})
                elif m.get("ok") is False:
                    unavailable = True
        if not metas and not unavailable and title_checks < max_title_checks and it.get("title"):
            title_checks += 1
            for repo in search_repos(it["title"], limit=2):
                metas.append(repo)
        item["github_candidates"] = metas[:3]
        item["github_meta"] = metas[0] if metas else None
        if metas:
            best = metas[0]
            item["reproducible"] = any(m.get("exists") and m.get("reproducible", True) for m in metas)
            reason = f"GitHub 仓库 {best.get('repo', '')} 已校验存在"
            if best.get("stars"):
                reason += f"，★{best['stars']}"
            if best.get("language"):
                reason += f"，{best['language']}"
            if best.get("archived"):
                reason += "，但仓库已归档"
            item["repro_reason"] = reason
        elif unavailable:
            item["reproducible"] = bool(it.get("github"))
            item["repro_reason"] = "GitHub 校验暂不可用，沿用摘要中的仓库链接"
        else:
            item["reproducible"] = False
            item["repro_reason"] = "未校验到公开 GitHub 仓库"
        out.append(item)
    return out
