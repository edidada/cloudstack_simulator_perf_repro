# GitHub Actions 运行 52370137924 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52370137924
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-28T19:36:15Z；更新时间：2026-12-28T20:03:57Z
- 配置提交：`6eec26b`（6eec26b5cf02c4164110ff9b1287522d410c1ec2）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-28T20:03:54.0597548Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-29）

- 候选 `c562d57` 编译、部署、压测均成功（`Bench (candidate)` success），确认 `@Parameter` 注解缓存与 `ConcurrentHashMap` 改动可正常编译运行。
- `list_vms`：baseline p50 27.192 / p95 62.240 / p99 110.058 ms / 522.436 rps；candidate 12.427 / 21.168 / 28.864 ms / 1223.565 rps；p50 -54.30%、p95 -65.99%、p99 -73.77%、吞吐 +134.20%，错误率 0%，全部 PASS。
- `deploy_vm`：baseline p50 2710.716 / p95 3951.913 / p99 4126.279 ms / 1.473 rps / success 80；candidate 2178.307 / 11570.617 / 13106.494 ms / 1.341 rps / success 72；p50 -19.64%、p95 +192.79%（FAIL）、p99 +217.63%、吞吐 -8.96%（PASS）、错误率 0%（PASS）。候选分布明显双峰（p50 2.18s、p90 6.97s、max 16.66s），而 baseline 本次异常紧凑（max 4.18s）。
- 排查：候选 `jetty.log` 在压测窗口无异常/超时日志；候选 JFR GC Pause 最大约 9.7ms，无长停顿；`c562d57` 仅缓存不可变注解与字段列表、将 `fieldsForCmdClass` 改为 `ConcurrentHashMap`，不涉及 deploy 异步编排路径，无证据表明该提交导致 11s 级尾部延迟。判断为托管 Runner / 异步 job 调度的偶发尾部抖动，保持代码与门禁阈值不变。
- 已重新触发运行 `52377022260`（`workflow_dispatch`，配置 `main@07471e6`，候选 `c562d57`），初始状态 `queued`。
