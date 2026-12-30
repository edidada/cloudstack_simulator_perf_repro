# GitHub Actions 运行 52778620248 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52778620248
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-30T15:15:51Z；更新时间：2026-12-30T15:44:39Z
- 配置提交：`5490c00`（5490c003de69299fa15e062f604b5bc1015ef6be）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 门禁与指标

- 结论：`passed=false`。`Bench (candidate)` 与 `Bench (baseline)` 均成功，`Compare & Gate` 仅 `Compare results and enforce thresholds` 失败，为指标未达标而非流水线缺陷。
- `list_vms` PASS：baseline p50/p95/p99 11.05/58.76/96.24ms、829.59rps；candidate 15.06/24.74/36.96ms、1008.55rps；p95 -57.90%，吞吐 +21.57%，错误率 0%。
- `deploy_vm` PASS：baseline 2498.91/2998.38/7020.97ms、1.49rps；candidate 2015.26/2666.80/3354.92ms、4.32rps；p95 -11.06%，吞吐 +190.77%，错误率 0%。
- `cluster_create_200` FAIL：baseline 26009.02/49208.92/50181.75ms、3.71 台/s；candidate 33853.41/64002.35/64176.95ms、3.07 台/s；p95 +30.06%、吞吐 -17.27%，错误率 1.000%（198/200，两个 `code=530 Failed to deploy VM`，VM id 293/314，job `14046b44`/`2bbdec16`）。
- `cluster_create_1000` FAIL：baseline 22978.35/41996.56/51117.12ms、5.08 台/s；candidate 33024.76/66606.49/73378.19ms、3.49 台/s；p95 +58.60%、吞吐 -31.25%、错误率 0%。

## JFR/日志分析

- 候选 JFR 覆盖 109s，基线 91s（仅 `cluster_create_1000` 尾部）。候选 `jdk.SocketRead` 352.0s/6496 次 vs 基线 61.4s/1390 次；候选热点包括 `CapacityManagerImpl` 锁等待 37.9s/152 次、`ResourceCountDaoImpl.updateCountByDeltaForIds` 31.9s/111 次、`AsyncJobDaoImpl.updateLastPolled` 27.2s/476 次（基线 `queryJob` 2.5s/109 次）。
- 候选 Hikari `ConcurrentBag.borrow` 等待 14,586 次（基线 0），主要来自 `TransactionLegacy.getConnection <- lockRow/findById`，判断为 DB/行锁变慢导致连接池饱和并反压部署线程。
- 候选 `vmops.log` 中 `NullPointerException` 54 行、`Unable to allocate console` 5 次、`Secondary Storage Vm creation failure` 15 次；基线无同类异常。

## 备注

- 本运行日志抓取返回空（`logs-unavailable.txt`），指标与 JFR 分析基于下载的 `perf-comparison`/`perf-candidate`/`perf-baseline` artifact。
- 后续优化：提交 `0b24511` 将 IN_PROGRESS `last_polled` 写库节流从 5s 提高到 30s，已在后续运行 `52794655489` 验证四场景全部 PASS。
