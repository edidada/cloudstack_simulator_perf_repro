# GitHub Actions 运行 52377022260 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52377022260
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-28T20:15:51Z；更新时间：2026-12-28T20:37:47Z
- 配置提交：`07471e6`（07471e62516fc2b567e95781f1e37c7b98d31da6）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-28T20:37:43.2617834Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（deploy_vm 尾部抖动）

- 本次 `list_vms` 全部 PASS：baseline p50 14.172 / p95 27.863 / p99 41.213ms / 1066.834rps；candidate 12.892 / 21.620 / 29.468ms / 1183.571rps；p50 -9.03%、p95 -22.41%、p99 -28.50%、吞吐 +10.94%、错误率 0%。
- 本次 `deploy_vm` 仅尾部失败：baseline p50 2478.533 / p95 2932.368 / p99 3114.494ms / 1.588rps / 80 成功；candidate 2866.274 / 11894.375 / 12102.859ms / 1.152rps / 74 成功；p50 +15.64%、吞吐 -27.46%、错误率 0% PASS，p95 +305.62%、p99 +288.60% FAIL。
- 历史 `docs/github_action/` 中 deploy_vm 的约 12s 双峰尾部在 baseline 与 candidate 两侧都反复出现（如 50601439859 baseline p95 9829ms、50604075226 baseline 12003ms、50655422336 baseline 10773ms、52349229805 baseline p95 22483ms；candidate 50655422336 11917ms、52349229805 7543ms），属于 Runner/异步部署偶发尾部波动，与 `c562d57`（仅缓存 `@Parameter` 注解查找，3 文件 +22/-5，不触及 deploy 异步编排）无直接因果。
- 本次 baseline/candidate `jetty.log` 压测窗口未见 ERROR/超时，错误率均为 0%。保留 `c562d57`、保留门禁阈值，重新触发一次验证。
