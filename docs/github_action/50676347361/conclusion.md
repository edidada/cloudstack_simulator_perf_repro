# GitHub Actions 运行 50676347361 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50676347361
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T20:31:57Z；更新时间：2026-12-20T20:53:54Z
- 配置提交：`a46fbb5`（a46fbb5817c45d1dcbc1641fda337e7967c67c19）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析

- 验证对象：基线 `apache/cloudstack@4.20@365da094b0c2cebc2f29eeccd341d43bfe9fda85`；候选 `wiseism/cloudstack@edidada/4.20@05badadf5394f9009b6c51fe20f6c82c379d5622`（第 24 轮 `AgentAttache.getNextSequence` 原子计数器）；配置 `a46fbb5`。`perf-comparison.json` `passed: true`，三个 job 全部 `success`。
- `list_vms`：baseline p50 11.065ms / p95 60.412ms / p99 97.569ms / 827.810 rps / 0 错误（37317 成功）；candidate p50 13.236ms / p95 22.310ms / p99 29.538ms / 1153.797 rps / 0 错误（52002 成功）；变化 p50 +19.62%、p95 -63.07%、p99 -69.73%、吞吐 +39.38%。四项门禁均通过。
- `deploy_vm`：baseline p50 2508.793ms / p95 3152.247ms / p99 3458.241ms / 1.488 rps / 0 错误（80 成功）；candidate p50 2427.085ms / p95 3068.277ms / p99 3212.209ms / 1.585 rps / 0 错误（80 成功）；变化 p50 -3.26%、p95 -2.66%、p99 -7.11%、吞吐 +6.52%。门禁通过。
- 压测时间窗（UTC）与 JFR：candidate list 20:50:20–20:51:20、deploy 20:51:20–20:52:51；baseline list 20:50:53–20:51:53、deploy 20:51:53–20:53:27。candidate deploy `JavaMonitorEnter` 总等待 4.75s（baseline 13.62s），`ClusteredDirectAgentAttache` 3.43s（baseline 8.99s），其中 `AgentAttache.send` 3.04s、`sendNext` 0.39s；上一轮 2.59s 的 `AgentAttache.getNextSequence` 热点已从 JFR MonitorEnter 中消失，验证原子计数器有效。candidate deploy 其余为 JDBC `ConnectionImpl` 0.68s、`AgentRoutingResource` 0.49s；list MonitorEnter 仅 0.82s，主要是 `NativePRNG` 0.56s。线程停车仍以线程池空闲等待为主，未见死锁或异常堆积。
- 日志：`jetty.log` 仅有既有的 SYSLOG `localhost:4560` 连接失败与 Maven/Servlet 扫描告警，无新增 API 异常；artifact 未包含 `mysql-slow.log`（与近期运行一致）。`deploy_vm` 样本量 80，p95/p99 受 Runner/Simulator 调度波动影响，本轮 p95 改善幅度较小但仍达标。
- 结论：`05badad` 通过门禁，`list_vms` 保持大幅低延迟与高吞吐（p95 -63.07%、吞吐 +39.38%），`deploy_vm` 小幅改善且错误率 0，保留为当前候选，不回退、无需重跑。
