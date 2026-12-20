#!/usr/bin/env bash
# 归档 wiseism/cloudstack_simulator_perf_repro 的 GitHub Actions 运行日志与结论。
# 用法（WSL）：
#   bash scripts/archive_github_action_run.sh                 # 归档最近 20 次中尚未归档/仍在运行快照的运行
#   bash scripts/archive_github_action_run.sh <run-id> [...]  # 归档指定运行
# 输出：docs/github_action/<run-id>/{run.json,logs.txt.gz,conclusion.md}
set -euo pipefail

REPO="wiseism/cloudstack_simulator_perf_repro"
WORKFLOW="fork-perf.yml"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT_DIR="${ROOT_DIR}/docs/github_action"
mkdir -p "${OUT_DIR}"

generate_conclusion() {
  local dir="$1"
  python3 - "$dir" <<'PY'
import json, os, sys, re

d = sys.argv[1]
with open(os.path.join(d, "run.json"), encoding="utf-8") as f:
    j = json.load(f)

status = j.get("status") or ""
conclusion = j.get("conclusion") or ""
head = (j.get("headSha") or "")
marker = "AUTO:IN_PROGRESS"
out = os.path.join(d, "conclusion.md")

if status != "completed" and os.path.exists(out):
    if marker not in open(out, encoding="utf-8").read():
        sys.exit(0)
if status == "completed" and os.path.exists(out):
    if marker not in open(out, encoding="utf-8").read():
        sys.exit(0)

lines = []
lines.append(f"# GitHub Actions 运行 {j.get('databaseId')} 结论")
lines.append("")
if status == "completed":
    lines.append(f"- 运行链接：{j.get('url')}")
    lines.append(f"- 触发工作流：{j.get('displayTitle')}")
    lines.append(f"- 状态：`{status}` / 结论：`{conclusion}`")
    lines.append(f"- 创建时间：{j.get('createdAt')}；更新时间：{j.get('updatedAt')}")
    lines.append(f"- 配置提交：`{head[:7]}`（{head}）")
    lines.append("")
else:
    lines.append("> 运行尚未完成，本文件为自动快照，完成后重新运行归档脚本会刷新。")
    lines.append(f"> {marker}")
    lines.append("")
    lines.append(f"- 运行链接：{j.get('url')}")
    lines.append(f"- 状态：`{status}`；结论：`{conclusion or '待定'}`")
    lines.append(f"- 创建时间：{j.get('createdAt')}；更新时间：{j.get('updatedAt')}")
    lines.append(f"- 配置提交：`{head[:7]}`（{head}）")
    lines.append("")

jobs = j.get("jobs") or []
if jobs:
    lines.append("## Jobs 摘要")
    lines.append("")
    lines.append("| Job | 状态 | 结论 | 异常步骤 |")
    lines.append("| --- | --- | --- | --- |")
    for job in jobs:
        bad = []
        for st in job.get("steps") or []:
            c = st.get("conclusion") or ""
            if c and c not in ("success", "skipped"):
                bad.append(f"{st.get('name')}={c}")
        lines.append(f"| {job.get('name')} | {job.get('status')} | {job.get('conclusion') or '-'} | {'<br>'.join(bad) or '-'} |")
    lines.append("")

if status == "completed":
    errs = []
    for name in ("logs.txt", "logs.txt.gz"):
        p = os.path.join(d, name)
        if not os.path.exists(p):
            continue
        if name.endswith(".gz"):
            import gzip
            fh = gzip.open(p, "rt", encoding="utf-8", errors="replace")
        else:
            fh = open(p, encoding="utf-8", errors="replace")
        pat = re.compile(r"(致命错误|Internal Server Error|HTTP [45]\d\d|##\[error\]|BUILD FAILURE|FAILURE:|no command sent|unable to verify)")
        with fh:
            for line in fh:
                if pat.search(line):
                    clean = line.rstrip()[:400]
                    if clean not in errs:
                        errs.append(clean)
                    if len(errs) >= 15:
                        break
        break
    if errs:
        lines.append("## 日志关键错误行（自动摘录）")
        lines.append("")
        for e in errs:
            lines.append(f"- `{e.replace('`', "'")}`")
        lines.append("")

lines.append("## 备注")
lines.append("")
if status == "completed":
    lines.append("- 自动生成结论，人工分析可在本文件补充。")
else:
    lines.append("- 等待运行完成后重新执行 `scripts/archive_github_action_run.sh <run-id>` 更新日志与结论。")
lines.append("")

with open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines))
PY
}

archive_run() {
  local id="$1"
  local dir="${OUT_DIR}/${id}"
  mkdir -p "${dir}"
  gh run view "${id}" -R "${REPO}" --json databaseId,status,conclusion,createdAt,updatedAt,headSha,headBranch,event,url,displayTitle,jobs > "${dir}/run.json"

  local status
  status="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1],encoding="utf-8")).get("status") or "")' "${dir}/run.json")"

  if [[ "${status}" == "completed" ]]; then
    if [[ ! -s "${dir}/logs.txt" && ! -s "${dir}/logs.txt.gz" ]]; then
      local tmp
      tmp="$(mktemp)"
      if gh run view "${id}" -R "${REPO}" --log > "${tmp}" 2>/dev/null && [[ -s "${tmp}" ]]; then
        gzip -c "${tmp}" > "${dir}/logs.txt.gz"
        rm -f "${dir}/logs-unavailable.txt"
      else
        rm -f "${tmp}"
        echo "gh run view --log 返回空（运行取消或日志不可用）" > "${dir}/logs-unavailable.txt"
      fi
      rm -f "${tmp}"
    fi
  fi

  generate_conclusion "${dir}"
  echo "archived ${id} status=${status}"
}

if [[ $# -gt 0 ]]; then
  for id in "$@"; do archive_run "${id}"; done
else
  ids="$(gh run list --workflow "${WORKFLOW}" -R "${REPO}" --limit 20 --json databaseId --jq '.[].databaseId')"
  for id in ${ids}; do
    dir="${OUT_DIR}/${id}"
    if [[ ! -d "${dir}" ]] || grep -q "AUTO:IN_PROGRESS" "${dir}/conclusion.md" 2>/dev/null; then
      archive_run "${id}"
    fi
  done
fi