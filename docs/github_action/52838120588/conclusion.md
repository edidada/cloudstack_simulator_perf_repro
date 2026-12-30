# GitHub Actions 运行 52838120588 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52838120588
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-30T20:55:01Z；更新时间：2026-12-30T21:22:01Z
- 配置提交：`cab35ea`（cab35eab7566e3e406789d4477accd804e9f0ea6）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-30T21:21:58.3133537Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-31 05:30）

- 结论：`Compare & Gate` 失败，`cluster_create_200`、`cluster_create_1000` 两个批量场景 p95 与吞吐均超阈值（p95 退化 <= +20%、吞吐下降 <= 15%）；`list_vms`、`deploy_vm` 通过。候选为 `539749e`（`LazyCache` 未命中改为 Caffeine 分桶锁外加载后 put），基线 `887b0708`，配置 `main@cab35ea`。
- 关键指标（baseline → candidate，错误率四场景均 0.000%）：
  - `list_vms`：p50 9.21→15.08ms（+63.74%）、p95 52.86→24.33ms（-53.96%）、p99 87.15→34.03ms（-60.95%）、吞吐 952.77→1021.73rps（+7.24%），PASS。
  - `deploy_vm`：p50 2536.48→1915.06ms（-24.50%）、p95 3174.41→2505.65ms（-21.07%）、p99 3203.14→2878.68ms（-10.13%）、吞吐 1.58→4.94rps（+212.52%），PASS。
  - `cluster_create_200`：p50 25084.76→32218.91ms（+28.44%）、p95 40702.54→62661.34ms（+53.95%，FAIL）、p99 43142.02→63017.93ms（+46.07%）、吞吐 4.56→3.15rps（-30.82%，FAIL）。
  - `cluster_create_1000`：p50 23864.16→30413.81ms（+27.46%）、p95 40683.21→58465.84ms（+43.71%，FAIL）、p99 46777.12→70593.48ms（+50.92%）、吞吐 5.14→3.87rps（-24.61%，FAIL）。
- 证据与归因：artifact `perf-baseline`/`perf-candidate`/`perf-comparison` 已下载至 `D:\temp\run52838120588\{base,cand,comp}`。候选 `jetty.log` 无 5xx、无异常；`vmops.log-tail.gz` 仅 1 次 `VolumeStatsTask` NPE（与基线同源，无 RootCA/CertUtils 回归）；日志无 Hikari 连接超时/死锁；候选 `api.log-tail.gz` 111,708 行 vs 基线 73,245 行（慢场景导致更多 job 轮询）。归因：`539749e` 去掉 Caffeine `computeIfAbsent` 分桶锁后，`ApiServer.checkCommandAvailable` 每请求读取缺失的账号级配置 `ApiAllowedSourceCidrList.valueIn(accountId)`（loader 返回 null 不缓存），128 并发的 cluster_create 请求全部同时穿透到 DB，造成读放大并挤占编排写路径连接与 DB 资源，使两个批量场景 p95 与吞吐退化；此前该锁客观上起到读限流作用。
- 已采取动作：在 `edidada/4.20` 用 `git revert` 回退 `539749e`，提交 `1926565`（工作树与第十轮候选 `ec093e5` 完全一致，已核对 `git diff ec093e5 HEAD` 为空），推送 `wiseism/edidada/4.20`；重新触发 `fork-perf.yml`（`--ref main`）得到运行 `52843143802`（配置 `main@372d630`），2026-12-31T21:25:35Z 入队。
- 后续方向：`ConfigDepot`/`ConfigKey.valueIn` 的缺失配置读取不应通过“去掉锁”来解决，可考虑在账号配置写入路径（`updateAccountDetails`/`ConfigurationDaoImpl.update`）正确失效缓存的前提下做短 TTL 负缓存，或在 `ApiServer.checkCommandAvailable` 对未配置账号做请求级/账号级安全缓存（需保证权限变更立即生效），作为后续独立小步优化并单独 A/B。