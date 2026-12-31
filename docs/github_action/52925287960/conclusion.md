# GitHub Actions 运行 52925287960 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52925287960
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-31T07:41:14Z；更新时间：2026-12-31T08:16:19Z
- 配置提交：`9d2fff3`（9d2fff3748fa52b07259ef3a917ce807333cb61b）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-31T08:16:14.6347030Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。


## 人工分析（2026-12-31 16:20 +08:00）

- 运行 `52925287960`（配置 `main@9d2fff3`，候选 `2e3e1b4`，基线 `887b0708`）`completed/failure`：Bench (baseline) 与 Bench (candidate) 均 success，Compare & Gate 的 Compare results and enforce thresholds 失败。
- 四场景结果（perf-comparison.json）：`list_vms` p50 15.597→21.369（+37.01%）、p95 37.769→37.721（-0.13%）、p99 64.243→60.974（-5.09%）、吞吐 888.225→698.477（-21.36%）→ 吞吐检查 FAIL；`deploy_vm` p50 2673.242→2716.644（+1.62%）、p95 12039.445→7319.164（-39.21%）、p99 16771.53→10295.211（-38.61%）、吞吐 1.342→3.127（+133.01%）→ PASS；`cluster_create_200` p50 26680.951→54759.627（+105.24%）、p95 45825.712→90375.288（+97.22%）、p99 46791.617→90845.154（+94.15%）、吞吐 3.973→2.179（-45.15%）、候选错误率 0.5%（1/200 失败）→ p95/吞吐 FAIL；`cluster_create_1000` p50 22984.814→41219.424（+79.33%）、p95 41710.345→100913.427（+141.94%）、p99 51228.854→118217.087（+130.76%）、吞吐 5.068→2.596（-48.78%）→ p95/吞吐 FAIL。
- 结论：候选 `2e3e1b4`（非 Global 作用域缺失配置负缓存）导致 `cluster_create_200`/`cluster_create_1000` 明显退化（吞吐接近腰斩、p95 翻倍），`list_vms` 吞吐退化 21.36%，仅 `deploy_vm` 通过；与第十一轮（`539749e`）类似的“配置缓存改动引发 cluster_create 退化”模式。建议下一轮先在 `edidada/4.20` 上 `git revert 2e3e1b4`，推送 `wiseism/edidada/4.20` 并触发第十四轮，确认恢复到第十二轮（`1926565`）水平；如需复现实验再单独用 JFR/日志定位。