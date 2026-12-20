#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对比 baseline 与 candidate 的压测结果，输出 Markdown 摘要并执行回归门禁。

判定规则（逐场景）：
  1. 基线/候选任一场景执行失败 -> 不通过（视为环境或代码不可用）。
  2. 候选错误率 error_rate_pct > --max-error-rate-pct -> 不通过。
  3. 基线错误率超过同一上限 -> 结果不可信，不通过。
  4. p95 延迟退化比例 (cand-baseline)/baseline*100 > --p95-regression-pct -> 不通过。
  5. 吞吐下降比例 (baseline-cand)/baseline*100 > --throughput-drop-pct -> 不通过。

全部场景通过退出码 0，否则退出码 1。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Dict, List, Optional


def load_report(path: str) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def pct_change(candidate: Optional[float], baseline: Optional[float]) -> Optional[float]:
    if candidate is None or baseline is None or baseline == 0:
        return None
    return (candidate - baseline) / baseline * 100.0


def fmt(value: Optional[float], digits: int = 2, suffix: str = "") -> str:
    if value is None:
        return "N/A"
    return ("%." + str(digits) + "f%s") % (value, suffix)


def fmt_pct(value: Optional[float]) -> str:
    if value is None:
        return "N/A"
    return "%+.2f%%" % value


def evaluate_scenario(
    name: str,
    baseline: Optional[Dict[str, Any]],
    candidate: Optional[Dict[str, Any]],
    p95_regression_pct: float,
    throughput_drop_pct: float,
    max_error_rate_pct: float,
) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    def add_check(check_id: str, passed: bool, detail: str) -> None:
        checks.append({"id": check_id, "passed": bool(passed), "detail": detail})

    base_status = (baseline or {}).get("status")
    cand_status = (candidate or {}).get("status")
    add_check(
        "status",
        base_status == "ok" and cand_status == "ok",
        "baseline=%s, candidate=%s" % (base_status, cand_status),
    )

    base_lat = ((baseline or {}).get("latency_ms") or {})
    cand_lat = ((candidate or {}).get("latency_ms") or {})
    base_p95 = base_lat.get("p95")
    cand_p95 = cand_lat.get("p95")
    p95_change = pct_change(cand_p95, base_p95)
    if p95_change is None:
        add_check("p95", False, "缺少有效 p95 数据（baseline=%s, candidate=%s）" % (base_p95, cand_p95))
    else:
        add_check(
            "p95",
            p95_change <= p95_regression_pct,
            "p95 变化 %+.2f%%（阈值 <= +%.2f%%）" % (p95_change, p95_regression_pct),
        )

    base_rps = (baseline or {}).get("throughput_rps")
    cand_rps = (candidate or {}).get("throughput_rps")
    rps_change = pct_change(cand_rps, base_rps)
    drop = None if rps_change is None else -rps_change
    if drop is None:
        add_check("throughput", False, "缺少有效吞吐数据（baseline=%s, candidate=%s）" % (base_rps, cand_rps))
    else:
        add_check(
            "throughput",
            drop <= throughput_drop_pct,
            "吞吐变化 %+.2f%%（下降 %.2f%%，阈值 <= %.2f%%）"
            % (rps_change, drop, throughput_drop_pct),
        )

    base_err = (baseline or {}).get("error_rate_pct")
    cand_err = (candidate or {}).get("error_rate_pct")
    add_check(
        "candidate_error_rate",
        cand_err is not None and cand_err <= max_error_rate_pct,
        "candidate 错误率 %s（阈值 <= %.2f%%）" % (fmt(cand_err, 3, "%"), max_error_rate_pct),
    )
    add_check(
        "baseline_error_rate",
        base_err is not None and base_err <= max_error_rate_pct,
        "baseline 错误率 %s（阈值 <= %.2f%%，超出说明基线环境异常）"
        % (fmt(base_err, 3, "%"), max_error_rate_pct),
    )

    p50_change = pct_change(cand_lat.get("p50"), base_lat.get("p50"))
    p99_change = pct_change(cand_lat.get("p99"), base_lat.get("p99"))

    return {
        "scenario": name,
        "passed": all(c["passed"] for c in checks),
        "checks": checks,
        "metrics": {
            "baseline": {
                "p50_ms": base_lat.get("p50"),
                "p95_ms": base_p95,
                "p99_ms": base_lat.get("p99"),
                "throughput_rps": base_rps,
                "error_rate_pct": base_err,
                "success_count": (baseline or {}).get("success_count"),
            },
            "candidate": {
                "p50_ms": cand_lat.get("p50"),
                "p95_ms": cand_p95,
                "p99_ms": cand_lat.get("p99"),
                "throughput_rps": cand_rps,
                "error_rate_pct": cand_err,
                "success_count": (candidate or {}).get("success_count"),
            },
            "delta_pct": {
                "p50": p50_change,
                "p95": p95_change,
                "p99": p99_change,
                "throughput": rps_change,
            },
        },
    }


def build_markdown(report: Dict[str, Any]) -> str:
    lines: List[str] = []
    verdict = "✅ 通过" if report["passed"] else "❌ 未通过"
    lines.append("## CloudStack Fork 性能验证结果：%s" % verdict)
    lines.append("")
    lines.append(
        "- 基线：`%s@%s`（commit `%s`）"
        % (
            report["targets"]["baseline"]["repo"],
            report["targets"]["baseline"]["ref"],
            report["targets"]["baseline"].get("commit") or "unknown",
        )
    )
    lines.append(
        "- 候选：`%s@%s`（commit `%s`）"
        % (
            report["targets"]["candidate"]["repo"],
            report["targets"]["candidate"]["ref"],
            report["targets"]["candidate"].get("commit") or "unknown",
        )
    )
    lines.append(
        "- 阈值：p95 退化 <= %+.2f%%，吞吐下降 <= %.2f%%，错误率 <= %.2f%%"
        % (
            report["thresholds"]["p95_regression_pct"],
            report["thresholds"]["throughput_drop_pct"],
            report["thresholds"]["max_error_rate_pct"],
        )
    )
    lines.append("")
    lines.append("| 场景 | 版本 | p50 (ms) | p95 (ms) | p99 (ms) | 吞吐 (rps) | 错误率 |")
    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: |")
    for item in report["scenarios"]:
        b = item["metrics"]["baseline"]
        c = item["metrics"]["candidate"]
        lines.append(
            "| `%s` | baseline | %s | %s | %s | %s | %s |"
            % (
                item["scenario"],
                fmt(b["p50_ms"]),
                fmt(b["p95_ms"]),
                fmt(b["p99_ms"]),
                fmt(b["throughput_rps"]),
                fmt(b["error_rate_pct"], 3, "%"),
            )
        )
        lines.append(
            "| `%s` | candidate | %s | %s | %s | %s | %s |"
            % (
                item["scenario"],
                fmt(c["p50_ms"]),
                fmt(c["p95_ms"]),
                fmt(c["p99_ms"]),
                fmt(c["throughput_rps"]),
                fmt(c["error_rate_pct"], 3, "%"),
            )
        )
    lines.append("")
    lines.append("| 场景 | 检查项 | 结果 | 说明 |")
    lines.append("| --- | --- | --- | --- |")
    for item in report["scenarios"]:
        for check in item["checks"]:
            lines.append(
                "| `%s` | %s | %s | %s |"
                % (
                    item["scenario"],
                    check["id"],
                    "PASS" if check["passed"] else "FAIL",
                    check["detail"].replace("|", "\\|"),
                )
            )
    lines.append("")
    failed = [s for s in report["scenarios"] if not s["passed"]]
    if failed:
        lines.append("未通过的场景：%s" % "、".join("`%s`" % s["scenario"] for s in failed))
    else:
        lines.append("所有场景均满足阈值，未发现相对基线的性能退化。")
    lines.append("")
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="对比 CloudStack 基线/候选压测结果")
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--p95-regression-pct", type=float, default=20.0)
    parser.add_argument("--throughput-drop-pct", type=float, default=15.0)
    parser.add_argument("--max-error-rate-pct", type=float, default=1.0)
    parser.add_argument("--summary-file", default=None, help="追加 Markdown 到该文件（如 GITHUB_STEP_SUMMARY）")
    parser.add_argument("--report", default=None, help="输出机器可读的对比报告 JSON")
    args = parser.parse_args(argv)

    baseline = load_report(args.baseline)
    candidate = load_report(args.candidate)
    base_meta = baseline.get("meta", {})
    cand_meta = candidate.get("meta", {})

    scenario_names: List[str] = []
    for src in (baseline, candidate):
        for name in (src.get("scenarios") or {}).keys():
            if name not in scenario_names:
                scenario_names.append(name)
    if not scenario_names:
        print("错误：基线/候选结果中没有任何场景", file=sys.stderr)
        return 1

    results = [
        evaluate_scenario(
            name,
            (baseline.get("scenarios") or {}).get(name),
            (candidate.get("scenarios") or {}).get(name),
            args.p95_regression_pct,
            args.throughput_drop_pct,
            args.max_error_rate_pct,
        )
        for name in scenario_names
    ]

    report: Dict[str, Any] = {
        "schema_version": 1,
        "passed": all(r["passed"] for r in results),
        "thresholds": {
            "p95_regression_pct": args.p95_regression_pct,
            "throughput_drop_pct": args.throughput_drop_pct,
            "max_error_rate_pct": args.max_error_rate_pct,
        },
        "targets": {
            "baseline": {
                "repo": base_meta.get("repo", "unknown"),
                "ref": base_meta.get("ref", "unknown"),
                "commit": base_meta.get("commit"),
                "label": baseline.get("label"),
            },
            "candidate": {
                "repo": cand_meta.get("repo", "unknown"),
                "ref": cand_meta.get("ref", "unknown"),
                "commit": cand_meta.get("commit"),
                "label": candidate.get("label"),
            },
        },
        "scenarios": results,
    }

    markdown = build_markdown(report)
    print(markdown)
    if args.summary_file:
        with open(args.summary_file, "a", encoding="utf-8") as fh:
            fh.write(markdown + "\n")
    if args.report:
        out_dir = os.path.dirname(os.path.abspath(args.report))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())