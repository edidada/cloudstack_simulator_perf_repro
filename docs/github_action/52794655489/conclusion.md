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

### 大 artifact 深挖与候选回归定位（2026-12-31 03:50）

- 已下载并解压 `perf-candidate`（63,417,131B）与 `perf-baseline`（46,893,496B）至 `D:\temp\run52794655489`（基线在 `baseline\`），含双方 `cloudstack-perf.jfr`（候选约 91s / 255MB，基线约 100s / 187MB，均覆盖 `cluster_create_1000` 尾部）、`jetty.log`、`vmops.log-tail.gz`、`api.log-tail.gz`；两侧均无 `mysql-slow.log`，`jetty.log` 无 5xx/530。
- `vmops.log-tail`（各最后 20 万行，约覆盖 `cluster_create_1000` 末尾 100s）：候选出现 41 次 `NullPointerException`，集中在 `RootCAProvider.generateCertificate → CertUtils.generateV3Certificate(CertUtils.java:242)`，用户态症状为 `ConsoleProxyManagerImpl` “Unable to allocate console proxy standby capacity”、`SecondaryStorageVmAlertAdapter` “Secondary Storage Vm creation failure … Unable to allocate capacity on zone [1] due to [null]”、`SimulatorManagerImpl` “unable to stop vm s-1-VM”（`MockVmManagerImpl.stopVM:503` NPE）；基线同窗口 0 次 CA NPE（仅 1 次 `VolumeStatsTask` NPE）。
- 根因定位：`CertUtils.java:242` 的 NPE 来自静态字段 `RootCAProvider.caKeyPair == null`。自研提交 `27c8929`（`ConfigDepotImpl` 将缺失配置的 `Optional.empty` 缓存 30s）使 `RootCAProvider.setupCA()` 在 `configDao.update` 直接写库生成 CA 密钥/证书后、立即经 `ConfigKey.value()`（走 `ConfigDepotImpl.getConfigStringValue`）读回时命中空值缓存，`loadRootCAKeyPair()` 返回 false，`configure()/start()` 失败后 `caKeyPair` 永久为 null；`ConfigurationDaoImpl.update` 不会失效 ConfigDepot 缓存，基线的 `cache.get(key)` 不会缓存 null 故不受影响。此前失败运行 `52778620248` 的 54 条 ConsoleProxy NPE 亦为同一原因。
- JFR 对比（`cluster_create_1000` 尾部）：候选 `jdk.SocketRead` 总时长 117.8s / 2086 次（基线 99.2s / 2358 次），`CapacityManagerImpl$2.doInTransactionWithoutResult` 15.2s/129（基线 15.3s/152）、`ResourceCountDaoImpl.updateCountByDeltaForIds` 6.0s/109（基线 8.0s/148）；基线 `AsyncJobManagerImpl.queryJob` 10.9s/265 在候选中消失（候选中 `AsyncJobDaoImpl.updateLastPolled` 仅 1.66s/13，30s 节流生效）。候选新增热点：`VolumeObject.updateVolumeInfo` 6.0s/40、`PrimaryDataStoreImpl.create` 4.5s/20、`AsyncJobManagerImpl.submitAsyncJob` 4.0s/54、`UsageEventUtils.saveUsageEvent` 3.45s/58、`ItWorkDaoImpl.update` 3.4s/47、`CheckedReservation.checkLimitAndPersistReservation` 3.15s/56、`ActionEventUtils.persistActionEvent` 2.86s/44、`VolumeDaoImpl.updateState` 2.49s/58、`UserVmManagerImpl.finalizeDeployment` 2.46s/33、`AccountManagerImpl.getAccount` 2.44s/46、`AsyncJobJoinMapDaoImpl.disjoinJob` 2.12s/19、`VolumeDaoImpl.getVMSnapshotSizeByPool` 1.68s/84。
- 线程等待：候选 `jdk.ThreadPark` 36,932 次（基线 11,938），其中 Hikari `ConcurrentBag.borrow/getConnection` 19,568 次（基线 0）；候选 `JavaMonitorEnter` 中 `ConcurrentHashMap$ReservationNode` 从基线 71,761 次降至几乎为 0（`3686deb` LazyCache `getIfPresent` 消除了 Caffeine `computeIfAbsent` 锁竞争），锁瓶颈转移为 Hikari 连接池等待。候选 ExecutionSample 中 `RootCA`/`CertUtils` 命中 68 次（基线 0），对应 CA NPE 的 CPU 与日志开销。
- 处置：在 `edidada/4.20` 提交 `ec093e5` 回退 `27c8929` 并推送 `wiseism/edidada/4.20`，触发新一轮 Fork Perf Verification（运行 `52826121239`，配置 `main@a396ead`，候选 `ec093e5`）。后续 `cluster_create_1000` p95 优化可围绕 Hikari 连接池竞争（`ConcurrentBag.borrow` 19,568 次）与 `VolumeObject.updateVolumeInfo`、`PrimaryDataStoreImpl.create`、`submitAsyncJob`、`UsageEventUtils.saveUsageEvent`、`CheckedReservation` 等写路径 DB 等待做小步 A/B。
