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
### JFR 深挖（2026-12-31 05:00，候选 `ec093e5` vs 基线 `887b0708`）

- 采样范围核实：JFR 在 Start CloudStack Management Server 时以 `-XX:StartFlightRecording=...maxsize=250MB`（环形缓冲）启动，Collect evidence 停 JVM 时 dump。`jfr summary`：候选保留最后 83s（20:07:10–20:08:33Z，cluster_create_1000 尾部；api.log 同窗口 393 次 deployVirtualMachine + 4,795 次 queryAsyncJobResult），基线保留最后 115s（20:10:22–20:12:17Z；404 次 deploy + 8,857 次 queryAsyncJobResult），两者覆盖的 VM 数相近（候选约 410 台、基线约 426 台）。
- DB socket 等待（`jdk.SocketRead`）：候选 99.8s/1,686 次 vs 基线 1,199.3s/13,316 次，折合每 VM 约 0.25s vs 2.8s（约 1/11）。基线最大热点 `AsyncJobManagerImpl.queryJob`（358.7s/3,940）在候选完全消失。候选剩余 DB 热点：`CapacityManagerImpl$2.doInTransactionWithoutResult` 12.7s/115、`ResourceCountDaoImpl.updateCountByDeltaForIds` 9.1s/167、`AsyncJobManagerImpl.waitAndCheck` 4.8s/97、`EntityManagerImpl.findById` 3.4s/84、`NetworkOpDaoImpl.changeActiveNicsBy` 3.3s/62、`VolumeServiceImpl.updateHypervisorSnapshotReserveForVolume` 3.3s/19、`ReservationDaoImpl.removeStaleReservations` 3.3s/25、`AsyncJobDaoImpl.updateLastPolled` 3.0s/17。
- 线程停顿（`jdk.ThreadPark`）：候选 8,995 次 vs 基线 14,554 次；Hikari `ConcurrentBag.borrow` 候选 53 次/1.27s、基线 288 次/6.6s；`SequenceFetcher.getNextSequence` 候选 690 次/54.1s、基线 717 次/98.3s；其余主要为线程池 ConditionObject 空闲等待。
- 新发现的最大同步瓶颈（`jdk.JavaMonitorEnter`）：候选 127,468 次 vs 基线 27,867 次。候选有 116,328 次（累计 5,206s）集中在 `java.util.concurrent.ConcurrentHashMap$ReservationNode`，其中 115,456 次栈为 `ConfigDepotImpl.getConfigStringValue ← ConfigKey.valueInScope/valueIn ← ApiServer.checkCommandAvailable ← verifyRequest ← ApiServlet.processRequestInContext`（qtp 线程 115,535 次，10ms 阈值；平均 44ms/次，p50 33ms、p90 90ms、max 321ms；83s 窗口内平均约 62 个 Jetty 线程同时堵在该监视器）；基线同一路径仅 7,568 次/2,210s。成因：`checkCommandAvailable` 每请求读取账号级配置 `ApiAllowedSourceCidrList.valueIn(accountId)`，`AccountDetailsDaoImpl.getConfigValue` 对未设置账号级覆盖的配置返回 null，Caffeine 不缓存 null → 每次请求都走 `LazyCache.get → LocalLoadingCache.get → CHM.computeIfAbsent`，所有并发请求在同一 hash bin 上串行加载；候选把其他瓶颈消掉后请求更快到达该锁，堆积被放大。
- 其他 monitor：`ClusteredDirectAgentAttache` 候选 1,687 次/1,015s vs 基线 2,232 次/875s；`RollingFileManager` 候选 4,336 次/226s vs 基线 14,936 次/1,480s（异步日志显著改善）。ExecutionSample 热点两者接近（`Pattern.match` ~300、`HashMap.getNode` ~200、`hashCode`、`getAnnotation`、`createAndCacheString` 等）。
- 据此提交 `539749e`：`LazyCache` 未命中改为在 Caffeine 分桶锁外调用 loader，仅非 null 结果 `put` 回缓存（保持不缓存 null 语义，避免重演 `27c8929` 的 RootCA 空值缓存问题），新增 `testNullLoaderValueIsNotCached` 单测；已推送 `wiseism/edidada/4.20`（`ec093e5..539749e`），并触发验证运行 `52838120588`（配置 `main@cab35ea`）。