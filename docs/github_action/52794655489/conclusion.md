# GitHub Actions 运行 52794655489 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52794655489
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-30T16:44:17Z；更新时间：2026-12-30T17:14:47Z
- 配置提交：`7fab95b`（7fab95be56b2154cdcf9ab8a6518f0b53abe1f4d）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析结论（2026-12-31）

- 候选 `0b24511` vs 基线 `887b0708`，`perf-comparison.json` 显示 `passed=true`，四个场景全部 PASS。
- `list_vms`：p50/p95/p99 9.708/17.321/26.458ms（基线 14.21/77.285/125.125ms），p50 -31.68%、p95 -77.59%、p99 -78.85%，吞吐 1536.677 rps（+139.45%），错误率 0%。
- `deploy_vm`：p50/p95/p99 1397.439/2072.376/2421.662ms（基线 2936.272/12937.957/17598.135ms），p50 -52.41%、p95 -83.98%、p99 -86.24%，吞吐 5.678 rps（+394.60%），错误率 0%。
- `cluster_create_200`：p50/p95/p99 30064.803/52335.33/52510.373ms（基线 32027.806/59118.413/61613.627ms），p50 -6.13%、p95 -11.47%、p99 -14.77%，吞吐 3.757 台/s（+17.66%），200/200 成功、错误率 0%。
- `cluster_create_1000`：p50/p95/p99 23212.325/58343.052/67136.883ms（基线 27592.106/51701.841/65116.727ms），p50 -15.87%、p95 +12.85%（在 +20% 阈值内）、p99 +3.10%，吞吐 4.667 台/s（+9.99%），1000/1000 成功、错误率 0%。
- 含 `0b24511`（IN_PROGRESS `last_polled` 写库节流 30s）的候选首次实现四场景全 PASS，cluster 场景错误率为 0，之前反复出现的 1%~1.5% `code=530` 错误本轮未复现。
