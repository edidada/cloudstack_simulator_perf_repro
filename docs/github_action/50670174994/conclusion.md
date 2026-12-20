# GitHub Actions 运行 50670174994 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50670174994
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T19:32:56Z；更新时间：2026-12-20T19:54:52Z
- 配置提交：`4d8c007`（4d8c007b731ed48e95cdf21592f2a568f2019252）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析

- 运行 `50670174994` 对应候选 `wiseism/cloudstack@edidada/4.20@9dd55b1`（第 22 轮 `DirectAgentAttache` 锁竞争优化）与基线 `apache/cloudstack@4.20@365da09`；三个 job 全部 `success`，`perf-comparison.json` 的 `passed` 为 `true`。
- `list_vms`：baseline p50 17.225ms / p95 33.521ms / p99 43.950ms / 888.837 rps / 0 错误（40060 成功）；candidate p50 12.906ms / p95 21.579ms / p99 28.513ms / 1186.948 rps / 0 错误（53490 成功）；变化 p50 -25.07%、p95 -35.63%、p99 -35.12%、吞吐 +33.54%。candidate 平均延迟 13.471ms（baseline 17.991ms）、max 64.944ms（baseline 123.883ms）。
- `deploy_vm`：baseline p50 2379.707ms / p95 3176.854ms / p99 6910.961ms / 1.497 rps / 0 错误（80 成功）；candidate p50 2423.782ms / p95 3004.520ms / p99 3090.765ms / 1.584 rps / 0 错误（80 成功）；变化 p50 +1.85%、p95 -5.42%、p99 -55.28%、吞吐 +5.81%。candidate 平均延迟 2499.498ms（baseline 2562.519ms）、max 3141.844ms（baseline 6950.237ms），长尾明显收敛。
- JFR 时间窗（UTC）：candidate list 19:51:46-19:52:46、deploy 19:52:46-19:54:17；baseline list 19:51:56-19:52:56、deploy 19:52:56-19:54:20。
- JFR 结论：candidate deploy 的 `JavaMonitorEnter` 总等待从 baseline 20.74s 降至 5.31s（-74%）；`ClusteredDirectAgentAttache` 从 12.72s 降至 3.76s，先前热点 `DirectAgentAttache.scheduleFromQueue`/`isClosed` 已不再进入前列，`9dd55b1` 锁优化有效。candidate list `MonitorEnter` 仅 0.75s（baseline 561.26s），Caffeine `ConcurrentHashMap.compute` 竞争进一步消失。
- 下一步热点：candidate deploy 剩余 `JavaMonitorEnter` 主要为 `ClusteredDirectAgentAttache` 3.76s（其中 `AgentAttache.getNextSequence` 2.59s，仍为 `synchronized` 对象方法）、`AgentAttache.sendNext` 0.78s、`AgentRoutingResource.execute(StopCommand)` 0.70s、JDBC `ConnectionImpl.prepareStatement` 0.53s。后续可优先评估 `getNextSequence` 改用原子计数器以解除与 `send`/`sendNext` 的对象监视器争用，并继续观察 `deploy_vm` 样本量（80）导致的分位数波动。
- 结论：`9dd55b1` 通过门禁，保留为当前候选；`list_vms` 与 `deploy_vm` 均未退化，`deploy_vm` p99 显著改善，无需回退。继续推进下一轮低风险优化。
