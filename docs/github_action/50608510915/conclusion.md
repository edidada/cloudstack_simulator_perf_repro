# GitHub Actions 运行 50608510915 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50608510915
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-20T09:37:18Z；更新时间：2026-12-20T10:01:43Z
- 配置提交：`b8da473`（b8da4739ec47ab359e6e2c732d5b466d3085e831）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-20T10:01:39.2843062Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析补充（JFR 与日志）

- 结论：`completed/failure`，两个 Bench job 全步骤成功，仅 Compare & Gate 因 `list_vms` 的 p95 与吞吐超阈值失败；`deploy_vm` 本轮 PASS。
- `list_vms`：baseline 38407 请求/0 错误/852.158 rps/p50 10.748/p95 57.276/p99 92.190 ms；candidate 27257 请求/0 错误/604.621 rps/p50 13.405/p95 85.229/p99 152.708 ms；p50 +24.72%、p95 +48.80%、p99 +65.64%、吞吐 -29.05%。
- `deploy_vm`：baseline 71 请求/0 错误/1.312 rps/p50 2608.693/p95 14667.053/p99 18758.341 ms；candidate 75 请求/0 错误/1.345 rps/p50 3225.905/p95 7141.488/p99 13632.831 ms；p50 +23.66%、p95 -51.31%、p99 -27.32%、吞吐 +2.52%，门禁 PASS。
- JFR 分析（`perf.json.generated_at` 为压测脚本启动时间）：baseline 脚本启动 09:54:56Z，`list_vms` 窗口约 09:55:12-09:55:57；candidate 启动 09:58:34Z，`list_vms` 窗口约 09:58:49-09:59:34。
  - 候选 `list_vms` 窗口内 `JavaMonitorEnter` 总计 1616 次/84.1s（全运行），其中 `RollingFileManager.checkRollover` 732 次/累计等待 62.8s（全运行约 63s；list 窗口内约 61s，单次最长 406ms），成为本次候选吞吐下降与 p95 抬升的主要瓶颈；基线全运行该锁仅 142 次/2.0s（list 窗口内几乎无等待）。
  - 候选 `ConcurrentHashMap.compute` 锁等待（`LazyCache.get` 未命中回源路径）524 次/8.7s，baseline 507 次/7.0s，两者同量级，说明 `3686deb` 的 `getIfPresent` 已把 LazyCache 命中读路径的锁竞争压低，本次退化并非 LazyCache 回归。
  - 滚动日志锁等待的调用来源中，API 热路径每请求日志占绝大多数：`ApiServer.checkCommandAvailable` 的 CIDR `logger.debug`（273 次）、`ApiServlet` 请求 START/END `logger.debug`、`DynamicRoleBasedAPIAccessChecker.checkAccess` Root Admin `logger.info` 以及 ACCESSLOGGER 审计日志；根因是 `com.cloud`/`org.apache.cloudstack` 默认 DEBUG 级别导致每请求多条同步 RollingFile 日志，在高并发下触发 `RollingFileManager.checkRollover` 锁竞争，且受 Runner 磁盘与日志滚动时机影响波动极大。
  - GC 暂停：候选 list 窗口 26 次/279.5ms（baseline 28 次/261.4ms），非本次退化主因。
- 修复动作：提交 `698ac5f`（`edidada/4.20`）将 `ApiServer.checkCommandAvailable` 的 CIDR 调试日志与 `ApiServlet` START/END 日志降为 TRACE 并加 `isTraceEnabled` 守卫，将 `DynamicRoleBasedAPIAccessChecker.checkAccess` 每请求 Root Admin INFO 日志降为 TRACE 并加守卫，减少 API 热路径每请求滚动日志写入及锁竞争；已推送 `wiseism/cloudstack@edidada/4.20`。保留 `3686deb`。
- 已触发新验证运行 `50611393351`（2026-12-20T10:07:31Z，配置 `ee4e03e`、候选 `698ac5f`），初始快照归档到 `docs/github_action/50611393351/`；本目录 `artifacts/perf-{baseline,candidate,comparison}.json` 已保存，完整 JFR 留 Actions artifact。
