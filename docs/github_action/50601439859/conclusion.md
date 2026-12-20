# GitHub Actions 运行 50601439859 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50601439859
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-20T08:22:53Z；更新时间：2026-12-20T08:45:12Z
- 配置提交：`a8381c1`（a8381c156af00fd1e0f08aaa902308e576bd6f29）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-20T08:45:08.4293678Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析结论

- 基线 `apache/cloudstack@4.20@365da09`，候选 `wiseism/cloudstack@edidada/4.20@4651cbb`；两个候选补丁 #12971/#13427 编译通过。
- `list_vms`：PASS。baseline 37324 请求/0 错误/827.971 rps/p50 11.121/p95 59.375/p99 95.479 ms；candidate 39970 请求/0 错误/886.748 rps/p50 16.228/p95 35.475/p99 59.050 ms；p95 -40.25%、p99 -38.15%、吞吐 +7.10%，p50 +45.92%。
- `deploy_vm`：FAIL（仅 p95 超阈值）。baseline 71 请求/0 错误/1.183 rps/p50 2637.614/p95 9829.114/p99 18939.985 ms；candidate 71 请求/0 错误/1.312 rps/p50 2166.757/p95 12182.810/p99 12508.977 ms；p95 +23.95%（阈值 <=+20%）、吞吐 +10.90%、p50 -17.85%、p99 -33.95%。
- JFR：候选压测期间 `JavaMonitorEnter` 18351 次（基线 1026 次），其中 17832 次、累计等待 340.56s 集中在 `ConfigDepotImpl.getConfigStringValue -> ConfigKey.valueIn -> LazyCache.get -> Caffeine LoadingCache.get -> ConcurrentHashMap.compute`，发生于 `list_vms` 窗口；GC 总暂停候选约 3.48s vs 基线 4.49s；`jetty.log` 压测窗口无业务 ERROR/WARN（仅启动/模拟器 SYSLOG TCP:4560 连接失败）。
- 动作：提交 `3686deb` 优化 `LazyCache.get`，命中时先 `cache.getIfPresent(key)` 避免每次读都进入 Caffeine `computeIfAbsent`/`ConcurrentHashMap.compute` 锁；已推送 `wiseism/cloudstack@edidada/4.20` 并触发运行 `50604075226`。
- 结论：long keep-alive 客户端 + #12971/#13427 使 `list_vms` p95 显著改善且通过门禁；`deploy_vm` p95 超标但 p50/p99/吞吐均改善且样本仅 71 次，需结合 `3686deb` 消除缓存锁竞争后再判定。`docs/github_action/50601439859/artifacts/` 已归档 perf JSON，完整 JFR 留在 Actions artifact。
