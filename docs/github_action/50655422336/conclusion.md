# GitHub Actions 运行 50655422336 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50655422336
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T17:15:36Z；更新时间：2026-12-20T17:39:42Z
- 配置提交：`7c48d8f`（7c48d8f7624e05a81d56fae4f03d433bce0dfc80）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-21）

### 门禁结论

运行 [50655422336](https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50655422336) completed / success，Bench (baseline)、Bench (candidate)、Compare & Gate 全部成功。基线 `apache/cloudstack@4.20@365da09`，候选 `wiseism/cloudstack@edidada/4.20@895a4a0`，配置 `7c48d8f`；两项场景全部通过默认门禁（p95 退化 <= 20%、吞吐下降 <= 15%、错误率 <= 1%）。

### 指标对比

| 场景 | 指标 | baseline | candidate | 变化 | 门禁 |
| --- | --- | ---: | ---: | ---: | --- |
| list_vms | p50 (ms) | 12.356 | 14.595 | +18.12% | 非门禁项 |
| list_vms | p95 (ms) | 73.206 | 24.466 | -66.58% | PASS |
| list_vms | p99 (ms) | 120.051 | 33.671 | -71.95% | - |
| list_vms | 吞吐 (req/s) | 692.954 | 1047.245 | +51.13% | PASS |
| list_vms | 错误率 | 0.000% | 0.000% | - | PASS |
| deploy_vm | p50 (ms) | 2784.970 | 2705.846 | -2.84% | 非门禁项 |
| deploy_vm | p95 (ms) | 10773.236 | 11916.871 | +10.62% | PASS |
| deploy_vm | p99 (ms) | 12264.473 | 13886.446 | +13.22% | - |
| deploy_vm | 吞吐 (req/s) | 1.289 | 1.271 | -1.40% | PASS |
| deploy_vm | 错误率 | 0.000% | 0.000% | - | PASS |

补充：`list_vms` baseline 成功 31237、candidate 成功 47212；candidate 平均延迟 15.267ms（baseline 23.079ms，-33.85%）、p90 21.482ms（baseline 54.327ms）、max 76.831ms（baseline 308.874ms）。`deploy_vm` baseline 成功 67、candidate 成功 69；两侧均 0 错误；candidate p50 改善但 p95/p99 仍主要受约 12-17s 的 Simulator/Runner 长尾影响。

### JFR 与日志分析

- 运行日志时间窗：candidate `list_vms` 17:36:15-17:37:16 UTC、`deploy_vm` 17:37:15-17:38:44 UTC；baseline `list_vms` 17:36:27-17:37:29 UTC、`deploy_vm` 17:37:28-17:39:13 UTC。
- 日志异步化生效：candidate 两个窗口的 `RollingFileManager.checkRollover` 锁等待均为 0（baseline list 84 次/3.12s、deploy 254 次/6.57s）；candidate list 的 Caffeine `ConcurrentHashMap.compute` 竞争也降为 0（baseline list 557 次/8.64s）。JavaMonitorEnter 总量 candidate list 109 次/1.64s（baseline 643 次/11.79s）、deploy 433 次/12.57s（baseline 551 次/18.97s）。
- candidate list 剩余主要锁等待为 `NativePRNG$RandomIO.implNextBytes` 67 次/1.09s 与 `SecureRandom` 24 次/0.30s，堆栈来自 `AccountVO.<init>` 的 `UUID.randomUUID()`；量级较小，暂不作为主优化项。
- candidate deploy 主要锁等待为 `ClusteredDirectAgentAttache` 10.63s、`DirectAgentAttache.scheduleFromQueue` 5.05s、`DirectAgentAttache.isClosed` 4.31s、JDBC `prepareStatement` 1.13s；与 baseline 同量级，仍是 Simulator/Agent 异步调度长尾的主要来源。
- `jetty.log` 两侧均只有既有的 SYSLOG TCP:localhost:4560 不可达与 `Appenders has no parameter that matches element properties` 噪声，无新增 API 异常或构建/启动错误。

### 结论与下一步

- 第 17 轮修正 `895a4a0`（实际生效的 `client/conf/log4j-cloud.xml.in` 异步日志）验证有效：消除了 `RollingFileManager` 锁竞争，`list_vms` p95/p99 大幅下降、吞吐提升 51.13%，`deploy_vm` p50 改善且 p95 在阈值内，门禁通过。
- 本轮不修改 CloudStack、不重复触发验证；保留当前候选状态。
- 下一步优化建议：优先分析 `deploy_vm` 的 12-17s 长尾与 `DirectAgentAttache`/`ClusteredDirectAgentAttache` 同步竞争、以及 Simulator 异步任务调度和清理耗时；`list_vms` 可继续观察 `NativePRNG` UUID 锁与 `AccountVO` 查询构造开销，但当前收益已显著，不建议放宽门禁阈值。
