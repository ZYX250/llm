"""GitHub API 真实校验（mock HTTP，不访问网络）。"""
import github_engine


class FakeResp:
    def __init__(self, status, data=None):
        self.status_code = status
        self._data = data or {}

    def json(self):
        return self._data


def setup_function():
    github_engine._CACHE.clear()


def test_parse_repo():
    assert github_engine.parse_repo("https://github.com/foo/bar.git") == ("foo", "bar")
    assert github_engine.parse_repo("foo/bar") == ("foo", "bar")
    assert github_engine.parse_repo("not a repo") == ("", "")


def test_check_repo_exists(monkeypatch):
    calls = {}

    def fake_get(url, headers=None, timeout=None, params=None):
        calls["url"] = url
        return FakeResp(200, {
            "full_name": "foo/bar", "html_url": "https://github.com/foo/bar",
            "stargazers_count": 123, "forks_count": 4, "language": "Python",
            "license": {"spdx_id": "MIT"}, "pushed_at": "2025-01-01T00:00:00Z",
            "archived": False, "open_issues_count": 2,
        })

    monkeypatch.setattr(github_engine.requests, "get", fake_get)
    r = github_engine.check_repo("foo/bar")
    assert r["ok"] and r["exists"]
    assert r["stars"] == 123 and r["license"] == "MIT"
    assert r["reproducible"] is True
    assert "foo/bar" in calls["url"]


def test_check_repo_404(monkeypatch):
    monkeypatch.setattr(github_engine.requests, "get", lambda *a, **k: FakeResp(404))
    r = github_engine.check_repo("foo/missing")
    assert r["ok"] is True and r["exists"] is False


def test_check_repo_rate_limited(monkeypatch):
    monkeypatch.setattr(github_engine.requests, "get", lambda *a, **k: FakeResp(403))
    r = github_engine.check_repo("foo/bar")
    assert r["ok"] is False and "限流" in r["error"]


def test_enrich_items_uses_verified_repo(monkeypatch):
    monkeypatch.setattr(github_engine, "check_repo", lambda url: {
        "ok": True, "exists": True, "repo": "foo/bar", "stars": 9,
        "reproducible": True, "license": "MIT",
    })
    items = [{"title": "X", "abstract": "a", "github": "https://github.com/foo/bar"}]
    out = github_engine.enrich_items(items, max_title_checks=0)
    assert out[0]["reproducible"] is True
    assert out[0]["github_meta"]["repo"] == "foo/bar"
    assert "9" in out[0]["repro_reason"]


def test_enrich_items_unavailable_keeps_abstract_link(monkeypatch):
    monkeypatch.setattr(github_engine, "check_repo", lambda url: {
        "ok": False, "exists": False, "error": "限流"})
    items = [{"title": "X", "abstract": "a", "github": "https://github.com/foo/bar"}]
    out = github_engine.enrich_items(items, max_title_checks=0)
    assert out[0]["reproducible"] is True   # 降级沿用摘要链接
    assert "暂不可用" in out[0]["repro_reason"]
