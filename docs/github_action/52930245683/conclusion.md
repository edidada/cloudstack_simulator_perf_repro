# GitHub Actions 运行 52930245683 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52930245683
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-31T08:19:18Z；更新时间：2026-12-31T08:50:19Z
- 配置提交：`38fe35a`（38fe35a36b5f2c34313847557cc960d598ec10e1）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-31 18:05 +08:00）

- 运行 `52930245683`（配置 `main@38fe35a`，候选 `e29b914`，基线 `887b0708`）`completed/success`（08:19:18Z→08:50:19Z）：Bench (baseline) 08:50:05Z success、Bench (candidate) 08:45:11Z success、Compare & Gate 08:50:19Z success，输出“所有场景均满足阈值，未发现相对基线的性能退化”。
- 四场景结果（perf-comparison.json，passed=true；阈值 p95 退化 <= +20%、吞吐下降 <= 15%、错误率 <= 1%）：
  - `list_vms`：p50 12.795→10.217（-20.15%）、p95 82.277→57.651（-29.93%）、p99 139.288→95.271（-31.60%）、吞吐 635.516→865.565 rps（+36.20%）、成功 28,647→39,014、错误率 0%/0% → PASS。
  - `deploy_vm`：p50 4919.431→2003.410（-59.28%）、p95 5856.230→2980.883（-49.10%）、p99 5987.064→3578.473（-40.23%）、吞吐 1.229→4.468 rps（+263.55%）、成功 66→211、错误率 0%/0% → PASS。
  - `cluster_create_200`：p50 33242.402→25263.225（-24.00%）、p95 52356.010→41576.756（-20.59%）、p99 56678.479→42915.961（-24.28%）、吞吐 3.341→4.562 rps（+36.55%）、成功 200/200、错误率 0% → PASS。
  - `cluster_create_1000`：p50 30677.367→25147.276（-18.03%）、p95 59733.382→50197.319（-15.96%）、p99 78512.452→57414.054（-26.87%）、吞吐 3.674→4.480 rps（+21.94%）、成功 999/1000、错误率 0.100%（阈值 1%）→ PASS。
- 结论：回退 `2e3e1b4` 后（`e29b914`，工作树与已验证的 `1926565` 相同）恢复到全 PASS，且四场景首次全部同向改善（p95/p99/吞吐均优于基线），`deploy_vm` 吞吐 +2.6 倍；本轮未改代码、未触发新运行。
- 唯一错误（`cluster_create_1000` 1/1000，历史 `code=530` 同签名）已定位完整日志链：VM 772（`i-2-772-VM`）于 08:42:48,985 刚由 Starting→Running；08:42:49,178 `DirectAgentCronJob-190` 处理的 ping 电源状态报告缺该 VM（`PowerReportMissing`），`VirtualMachinePowerStateSyncImpl.processMissingVmReport` 未落入 2×pingInterval 宽限期保护，直接按 `FollowAgentPowerOffReport` 置 Stopped → `UserVmManagerImpl` 判 “unexpectedly went to Stopped state” 并销毁 → Error → `DeployVMCmdByAdmin` 抛 `ConcurrentOperationException`（jobresultcode 530）。属 Simulator 电源状态同步与高并发部署的竞态，是上游既有行为（本分支对 `VirtualMachinePowerStateSyncImpl` 只改过日志与 LazyCache 读路径，未改判定逻辑），错误率 0.1% 在阈值内。
- JFR（候选 232MB vs 基线 236MB）：候选 DB socket 等待 91.9s/1,895 次，基线 496.4s/8,502 次（时长 -81.5%、次数 -78%）。候选剩余 DB 等待：`CapacityManagerImpl$2.doInTransactionWithoutResult` 16.1s/96、`ResourceCountDaoImpl.updateCountByDeltaForIds` 12.8s/167、`NetworkOpDaoImpl.changeActiveNicsBy` 4.5s/52、`AsyncJobManagerImpl.waitAndCheck` 4.0s/95、`EntityManagerImpl.findById` 3.1s/71、`VolumeDaoImpl.getVMSnapshotSizeByPool` 3.0s/161、`ReservationDaoImpl.removeStaleReservations` 2.8s/19、`ConfigDepotImpl.getConfigStringValueInternal` 1.8s/31。锁竞争事件候选 135,185 次（7,691s）vs 基线 93,602 次（4,504s）：`ConcurrentHashMap$ReservationNode` 仍居首（候选 125,310 次/5,978s，基线 78,404 次/2,868s，来自 LazyCache/ConfigDepot 缺失配置键的 computeIfAbsent 分桶锁），`ClusteredDirectAgentAttache` 候选 1,546 次/1,291s（均值 835ms）vs 基线 2,397 次/806s，`RollingFileManager` 候选 2,957 次/186s vs 基线 9,845 次/721s（异步文件日志生效）。
- 两侧 `jetty.log` 仅 log4j SYSLOG appender 连不上 localhost:4560 的噪声 ERROR，无 5xx；`api.log` 无 ERROR。本次 artifact 未含 `mysql-slow.log`。
- 下一步建议：① 候选继续对 DB 写热点做小步优化（`CapacityManagerImpl` 容量事务、`ResourceCountDaoImpl.updateCountByDeltaForIds`、`VolumeDaoImpl.getVMSnapshotSizeByPool` / `getNonDestroyedCountAndTotalByPool`）；② 评估 `ClusteredDirectAgentAttache` 锁竞争（平均等待升高）；③ 如再动 `ConfigDepotImpl` 缺失配置缓存，须规避 `ReservationNode` 分桶锁并保留失效语义（前两次 `27c8929`/`2e3e1b4`、`539749e` 已失败）；④ `code=530` 可考虑为 `processMissingVmReport` 增加“状态刚更新宽限期”判定并单独 A/B；⑤ `24b6c0c` 单独 A/B 归因仍待做。
