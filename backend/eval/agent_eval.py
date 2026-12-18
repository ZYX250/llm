"""Agent 任务评测：离线规划（默认）或 --live 端到端（需 API Key 与已入库论文）。

用法：
    cd backend && python eval/agent_eval.py          # 离线：规则规划器（不调 LLM）
    cd backend && python eval/agent_eval.py --live   # 线上：Planner→工具→Critic 全链路
产出：
    eval/agent_eval_report.json
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(HERE, "..")
sys.path.insert(0, BACKEND)

import llm  # noqa: E402
import planner  # noqa: E402

TASKS_PATH = os.path.join(HERE, "agent_tasks.json")
REPORT_PATH = os.path.join(HERE, "agent_eval_report.json")
REPORT_PATH_LIVE = os.path.join(HERE, "agent_eval_report_live.json")


def _is_subsequence(expected, planned):
    it = iter(planned)
    return all(t in it for t in expected)


def _row(query, expect, planned, params_ok, extra=None):
    row = {
        "query": query,
        "expect_tools": expect,
        "planned_tools": planned,
        "tool_recall": all(t in planned for t in expect),
        "order_ok": _is_subsequence(expect, planned),
        "params_ok": params_ok,
    }
    if extra:
        row.update(extra)
    row["success"] = row["tool_recall"] and row["order_ok"] and params_ok
    return row


def run_offline(tasks):
    llm.API_KEY = None            # 强制走规则路径，结果可复现
    rows = []
    for t in tasks:
        plan = planner.make_plan(t["query"])
        planned = [s.get("tool") for s in plan.get("steps") or []]
        params_ok = all((s.get("params") or {}).get("query") for s in plan.get("steps") or [])
        rows.append(_row(t["query"], t["expect_tools"], planned, params_ok,
                         {"source": plan.get("source", ""),
                          "plan_step_count": len(plan.get("steps") or [])}))
    return rows


def run_live(tasks):
    import agent
    import main

    if not main.papers_meta:
        main.load_state()
    if not main.vs.papers:
        main._restore_vectors()
    rows = []
    for t in tasks:
        try:
            # plan=None：让 AgentStateMachine 的 PlannerAgent 真正规划（有 API Key 时走 LLM）
            steps, result = agent.run_plan(t["query"], run_tool=main._run_tool, plan=None)
            planned = [s.get("tool") for s in steps]
            initial = result.get("planned_steps") or []
            params_ok = all((s.get("params") or {}).get("query") for s in initial)
            crit = result.get("critic") or {}
            r = _row(t["query"], t["expect_tools"], planned, params_ok,
                     {"critic_status": crit.get("status", ""), "error": result.get("error", ""),
                      "plan_source": result.get("plan_source", ""),
                      "plan_step_count": len(initial),
                      "initial_tools": [s.get("tool") for s in initial]})
            r["success"] = r["success"] and crit.get("status") != "fail" and bool(result.get("answer")) \
                and not result.get("error")
            rows.append(r)
        except Exception as e:
            rows.append({"query": t["query"], "expect_tools": t["expect_tools"], "planned_tools": [],
                         "success": False, "error": str(e)})
    return rows


def summarize(rows, mode):
    n = len(rows) or 1
    multi = [r for r in rows if len(r.get("expect_tools", [])) > 1]
    report = {
        "mode": mode,
        "n_tasks": len(rows),
        "n_success": sum(1 for r in rows if r.get("success")),
        "task_success_rate": round(sum(1 for r in rows if r.get("success")) / n, 4),
        "multi_step_tasks": len(multi),
        "multi_step_success_rate": round(
            sum(1 for r in multi if r.get("success")) / (len(multi) or 1), 4),
        "avg_planned_steps": round(
            sum(r.get("plan_step_count", len(r.get("planned_tools", []))) for r in rows) / n, 2),
        "note": ("离线：只验证规则规划器的工具选择与顺序，不代表线上回答质量。"
                 if mode == "offline-rule"
                 else "线上：跑 AgentStateMachine（PlannerAgent→ExecutorAgent→WriterAgent→CriticAgent）；"
                      "要求工具召回/顺序、Critic 非 fail、答案非空；avg_planned_steps 取初始计划步数。"),
        "rows": rows,
    }
    return report


def main():
    live = "--live" in sys.argv
    tasks = json.load(open(TASKS_PATH, encoding="utf-8"))
    rows = run_live(tasks) if live else run_offline(tasks)
    report = summarize(rows, "live" if live else "offline-rule")
    report_path = REPORT_PATH_LIVE if live else REPORT_PATH
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in report.items() if k != "rows"},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
