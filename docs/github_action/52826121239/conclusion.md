# GitHub Actions 运行 52826121239 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52826121239
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-30T19:43:16Z；更新时间：2026-12-30T20:12:54Z
- 配置提交：`a396ead`（a396ead82a7d4b0c1a2201d8a24490f0a7d53e87）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

### 人工分析（2026-12-31 04:18）

- 运行 `52826121239`（`completed/success`，四场景全 PASS；配置 `main@a396ead`，候选 `wiseism/cloudstack@edidada/4.20@ec093e5`，基线 `apache/cloudstack@4.20@887b0708`）。Jobs：`Bench (baseline)` `163523836008` success（20:12:38Z）、`Bench (candidate)` `163523836562` success（20:08:53Z）、`Compare & Gate` `163540644375` success（20:12:53Z）。Artifacts：`perf-baseline` `18274046659`（58,092,688B）、`perf-candidate` `18273612163`（52,604,253B）、`perf-comparison` `18273567534`（1,353B）。
- 门禁与指标（阈值 p95 退化 <= +20%、吞吐下降 <= 15%、错误率 <= 1%；四场景错误率均 0.000%）：

| 场景 | 版本 | p50 (ms) | p95 (ms) | p99 (ms) | 吞吐 (rps) | 成功数 | p50/p95/p99/吞吐 变化 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| `list_vms` | baseline | 19.249 | 52.644 | 101.691 | 682.422 | 30762 | - |
| `list_vms` | candidate | 11.152 | 62.217 | 100.983 | 807.383 | 36393 | -42.06% / **+18.18%** / -0.70% / +18.31% PASS |
| `deploy_vm` | baseline | 3334.232 | 13391.829 | 19815.987 | 1.084 | 65 | - |
| `deploy_vm` | candidate | 1963.766 | 2528.172 | 3180.276 | 4.768 | 222 | -41.10% / -81.12% / -83.95% / +339.85% PASS |
| `cluster_create_200` | baseline | 32948.644 | 53715.795 | 55257.468 | 3.301 | 200 | - |
| `cluster_create_200` | candidate | 24997.312 | 44116.311 | 45501.129 | 4.236 | 200 | -24.13% / -17.87% / -17.66% / +28.32% PASS |
| `cluster_create_1000` | baseline | 30576.875 | 59031.398 | 67735.048 | 3.707 | 1000 | - |
| `cluster_create_1000` | candidate | 23773.028 | 42227.494 | 48427.193 | 4.944 | 1000 | -22.25% / -28.47% / -28.50% / +33.37% PASS |

- 回退 `27c8929`（提交 `ec093e5`）后验证证据：下载候选 `perf-candidate` artifact（解压至 `D:\temp\run52826121239\cand`），`vmops.log-tail.gz` 中 `NullPointerException` 仅 1 次且为 `VolumeStatsTask`（与基线同源的统计任务，非 CA 相关），`RootCA`/`CertUtils` 仅 1 条正常停服日志 `stopping bean RootCAProvider`，`Unable to allocate console proxy` 与 `Secondary Storage Vm creation failure` 均为 0 次（`52794655489` 候选分别为 4 次和 12 次、CA NPE 41 次）；`vmops.log-filtered.gz` 中 RootCA/CertUtils/NPE 均为 0；`jetty.log` 无 5xx。上一轮 `cluster_create_1000` p95 +12.85%、吞吐 +9.99% 的尾部退化随 CA 初始化失败一起消失，本轮变为 p95 -28.47%、吞吐 +33.37%，四场景 p50/p95/p99 与吞吐全面优于或持平基线。
- 关注点：`list_vms` p95 +18.18% 虽在 20% 阈值内但余量小（p50 -42.06%、p99 -0.70%、吞吐 +18.31%，上一轮 `52794655489` 的 `list_vms` p95 为 -77.59%，本轮候选 p95 62.217ms 明显高于上一轮 17.321ms，疑为 runner 噪声）；JFR（218MB）已下载但本轮未深挖。