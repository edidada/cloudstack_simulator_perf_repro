# GitHub Actions 运行 50689099745 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50689099745
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T22:32:47Z；更新时间：2026-12-20T22:56:22Z
- 配置提交：`c46a173`（c46a17392e8f56f8f65f9b9e36c6538ae5b7d3a0）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析

- 验证对象：候选 `wiseism/cloudstack@edidada/4.20@5c65154`（`DirectAgentAttache.enqueueAndScheduleTask` 合并入队与调度到单次 `_tasksLock`），基线 `apache/cloudstack@4.20@365da09`。配置提交 `c46a173`。
- 指标与门禁：`list_vms` baseline p50 10.822ms / p95 61.361ms / p99 101.329ms / 813.523 rps / 0 错误，candidate p50 15.331ms / p95 24.795ms / p99 35.688ms / 998.353 rps / 0 错误，变化 p50 +41.67%、p95 -59.59%、p99 -64.78%、吞吐 +22.72%；`deploy_vm` baseline p50 2722.823ms / p95 12102.700ms / p99 17226.383ms / 1.312 rps / 0 错误（71 成功），candidate p50 2627.011ms / p95 10833.932ms / p99 14441.481ms / 1.247 rps / 0 错误（68 成功），变化 p50 -3.52%、p95 -10.48%、p99 -16.17%、吞吐 -4.95%。两场景错误率 0%，全部门禁检查 `passed: true`。
- JFR 时间窗（UTC）：baseline list 22:53:27-22:54:27、deploy 22:54:27-22:55:54；candidate list 22:52:47-22:53:47、deploy 22:53:47-22:55:18。
- candidate deploy `JavaMonitorEnter` 总等待 3.81s（baseline 16.97s）。热点：JDBC `ConnectionImpl` 2.47s（`prepareStatement` 1.27s、`ServerPreparedStatement.close` 0.86s），`ClusteredDirectAgentAttache` 0.98s，`AgentAttache.send` 0.87s（`send` 行 369/371，即 `addRequest` 与 `_currentSequence` 相关持锁区），`AgentRoutingResource.execute(StopCommand)` 0.31s，`AgentAttache.sendNext` 0.12s，`DirectAgentAttache.scheduleFromQueue` 仅 0.03s。上一轮（`50676347361`）`AgentAttache.send` 3.04s、`getNextSequence` 2.59s；本轮 `getNextSequence` 已从 MonitorEnter 热点消失，`send` 等待降至 0.87s；`DirectAgentAttache.scheduleFromQueue` 也由 9ms 级保持低位，说明 `5c65154` 的单次 `_tasksLock` 改动没有引入新的锁竞争。baseline deploy 的 `isClosed`（4.83s）、`scheduleFromQueue`（4.82s）、`log4j RollingFileManager.checkRollover`（3.17s）等热点在 candidate 不再出现。
- candidate list `JavaMonitorEnter` 总等待 2.18s（baseline 10.97s）：`sun.security.provider.SecureRandom`/`NativePRNG` 1.82s、Gson `ParameterizedTypeHandlerMap.copyOf` 0.20s；baseline 中占 10.53s 的 Caffeine `ConcurrentHashMap.compute` 已消失。线程停车主要是线程池空闲等待（`ConditionObject`、`SynchronousQueue`、`ForkJoinPool`），未见死锁。
- 日志：baseline `jetty.log` 1279 行、candidate 1307 行；均只有既有的 `SYSLOG TCP:localhost:4560` 不可达、Maven `PKIX`/Servlet 扫描告警和 Appender 配置噪声，无新增 API 异常；artifact 未包含 `mysql-slow.log`。
- 结论：`5c65154` 通过门禁，保留为当前候选；JFR 证实 `DirectAgentAttache` 锁竞争继续下降，下一轮热点转向 JDBC 连接/预编译语句、`AgentAttache.send` 的 `synchronized(this)` 持锁区（`addRequest` 与 `_currentSequence` 更新）和 `ClusteredDirectAgentAttache`。本轮 baseline deploy 长尾偏高（p95 12.1s），需后续多轮确认；不建议放宽门禁阈值。
