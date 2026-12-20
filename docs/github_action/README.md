# GitHub Actions 运行归档

本目录保存 `wiseism/cloudstack_simulator_perf_repro` 每次 Fork Perf Verification 运行的日志与结论。

## 目录结构

每个运行一个子目录 `docs/github_action/<run-id>/`：

- `run.json`：`gh run view --json` 导出的运行元数据，包含状态、结论、提交和 jobs/steps。
- `logs.txt.gz`：完整 job 日志压缩包（文本，可用 `zcat`/`gzcat` 查看）。
- `conclusion.md`：本次运行的结论、根因、已采取动作与关键指标。
- `logs-unavailable.txt`：日志不可用时（如运行被取消）记录说明。

## 归档方式

在 WSL 中执行：

```bash
cd /mnt/d/develops/git/github/cloudstack_simulator_perf_repro
bash scripts/archive_github_action_run.sh                 # 归档最近 20 次中尚未归档或仍为 in_progress 快照的运行
bash scripts/archive_github_action_run.sh <run-id> [...]  # 归档指定运行
```

归档完成后在配置仓库提交并推送：

```powershell
git add docs/github_action scripts/archive_github_action_run.sh
git commit -m "docs: 归档 GitHub Actions 运行日志与结论"
git push wiseism main
git push origin main
```

## 约定

- 每次 Fork Perf Verification 运行结束后需归档日志与结论。
- 运行进行中可先保存 `in_progress` 快照，完成后重新执行脚本下载日志并更新自动摘要；人工分析写入 `conclusion.md`（脚本不会覆盖已完成运行的人工结论）。