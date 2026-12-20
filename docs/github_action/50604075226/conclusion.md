# GitHub Actions 运行 50604075226 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50604075226
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-20T08:51:09Z；更新时间：2026-12-20T09:14:03Z
- 配置提交：`92e306b`（92e306b633e0e78432086eaf5acfd174898bf67f）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-20T09:14:00.1424593Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工补充

- 候选 `3686deb`（LazyCache getIfPresent）运行结果：`list_vms` baseline 38996 请求/0 错误/865.198 rps/p50 17.707/p95 34.574/p99 45.999 ms；candidate 32213 请求/0 错误/714.575 rps/p50 12.042/p95 71.157/p99 115.997 ms（p50 -31.99%，p95 +105.81%，吞吐 -17.41%）。
- `deploy_vm` baseline 72 请求/0 错误/1.327 rps/p50 2814.691/p95 12003.000/p99 13631.466 ms；candidate 65 请求/0 错误/1.082 rps/p50 2954.234/p95 15843.739/p99 19151.068 ms（p50 +4.96%，p95 +32.00%，吞吐 -18.46%）。
- 与运行 `50601439859` 相比基线与候选指标均波动较大，需结合 JFR/日志判断是 Runner 噪声还是回归。

## JFR / 日志分析（人工）

- `list_vms` 窗口（按 script 启动时间定位）：baseline 09:10:15-09:11:00 `JavaMonitorEnter` 20929 次/410.3s，其中 20770 次/406.8s 为 `ConfigDepotImpl.getConfigStringValue -> LazyCache.get -> Caffeine LoadingCache.get -> ConcurrentHashMap.compute`；candidate 09:11:10-09:11:55 仅 270 次/5.3s（LazyCache 路径 237 次/3.1s），确认 `3686deb` 有效消除 Caffeine compute 锁竞争。
- 两窗口 GC/safepoint：baseline GC 281.9ms、safepoint 112.6ms；candidate GC 244.3ms、safepoint 36.0ms。候选 list_vms 剩余尖刺含 log4j rollover 锁与 TTL 过期回源；`deploy_vm` 窗口 candidate 09:12:15 一次 1520ms G1Old（baseline 1090ms）。
- 结论：本次指标波动主要疑似托管 Runner 噪声/差异，暂不回退 `3686deb`，已触发复测运行 `50608510915`。
