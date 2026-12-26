"""默认关闭外部计费 API，保持测试离线可复现。

需要验证 rerank / 语义核验的用例自行 monkeypatch 环境变量或注入 fake client；
不要依赖开发者本机 .env 中的 DASHSCOPE_API_KEY。
"""
import os

os.environ.setdefault("RERANK_MODEL", "")
os.environ.setdefault("SEMANTIC_VERIFY", "0")
