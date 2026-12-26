"""tool_schemas.py — OpenAI 兼容 Function Calling 工具 schema（Agent ReAct 循环使用）"""


def _tool(name, desc, properties, required=None):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": desc,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": required or [],
            },
        },
    }


REACT_TOOLS = [
    _tool(
        "rag_qa",
        "对已入库论文做单篇/多篇抗幻觉 RAG 问答，返回带页码溯源与置信度的答案。",
        {
            "query": {"type": "string", "description": "要回答的问题"},
            "paper_ids": {"type": "array", "items": {"type": "string"},
                          "description": "限定论文 id 列表，留空表示全库"},
            "top_k": {"type": "integer", "description": "检索片段数，默认 6"},
        },
        ["query"],
    ),
    _tool(
        "dedup",
        "检测文献库中重复/相似版本（如 arXiv v1 与 v7）并给出保留建议。",
        {"query": {"type": "string", "description": "可留空"}},
    ),
    _tool(
        "read_translate",
        "列出已入库论文，供中英对照阅读与翻译。",
        {"query": {"type": "string", "description": "可留空"}},
    ),
    _tool(
        "arxiv_search",
        "检索 arXiv 论文并按本地文献库给出推荐理由，同时用 GitHub API 校验开源可复现性。",
        {
            "query": {"type": "string", "description": "检索式或论文名称"},
            "max_results": {"type": "integer", "description": "返回条数，默认 8"},
        },
        ["query"],
    ),
    _tool(
        "graph_review",
        "生成局域引用图谱，挖掘基石/衍生论文，输出领域综述与未来方向。",
        {"query": {"type": "string", "description": "可留空"}},
    ),
    _tool(
        "writing_copilot",
        "学术写作 Copilot：论文框架、TikZ/Mermaid/Graphviz 拓扑脚本、CSV 可视化、学术翻译。",
        {"query": {"type": "string", "description": "写作/绘图需求描述"}},
        ["query"],
    ),
    _tool(
        "ingest_papers",
        "根据论文名、arXiv 编号或参考文献列表自动检索并下载 arXiv PDF 入库解析。",
        {
            "query": {"type": "string", "description": "论文名或包含 arXiv 编号的文本"},
            "references": {"type": "array", "items": {"type": "string"},
                           "description": "参考文献条目列表"},
            "max_results": {"type": "integer", "description": "最多入库篇数，默认 3"},
        },
    ),
    _tool(
        "validate_ideas",
        "程序化校验库中 Future Work idea 是否已被后续 arXiv 论文解决（时间线 + 相似度）。",
        {
            "query": {"type": "string", "description": "可留空"},
            "scope": {"type": "array", "items": {"type": "string"},
                      "description": "论文 id 范围，留空表示全库"},
        },
    ),
    _tool(
        "general",
        "无法归类时的一般性回答。",
        {"query": {"type": "string"}},
    ),
]
