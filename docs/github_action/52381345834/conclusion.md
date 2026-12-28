# GitHub Actions 运行 52381345834 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52381345834
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-28T20:41:12Z；更新时间：2026-12-28T21:08:23Z
- 配置提交：`17f820a`（17f820a59ed63647512ce4919dfcf16da4219a9c）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-28T21:08:19.5417254Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-29 CI 监控轮）

- `Bench (baseline)`、`Bench (candidate)` 均 success，`Compare & Gate` 仅 `deploy_vm` p95 门禁失败。
- `list_vms` 全 PASS：baseline p50 16.357 / p95 98.331 / p99 164.579ms / 521.03rps / 23493 成功；candidate 17.778 / 29.687 / 41.000ms / 857.99rps / 38676 成功；p50 +8.69%、p95 -69.81%、p99 -75.09%、吞吐 +64.67%、错误率 0%。
- `deploy_vm`：baseline p50 2923.684 / p95 4525.452 / p99 5283.846ms / 1.407rps / 79 成功（max 7414.124）；candidate p50 2467.654 / p95 12127.918 / p99 18808.745ms / 1.267rps / 68 成功（p90 7491.942、max 22418.588）；p50 -15.60%、吞吐 -9.95%、错误率 0% PASS，p95 +167.99%、p99 +255.97% FAIL。
- 这是候选 `c562d57` 连续第 3 次在同形态的约 12s deploy 尾部失败（前两次 `52370137924`、`52377022260`）；虽然 `c562d57` 仅缓存 `@Parameter` 注解，理论上不涉及 deploy 异步编排，且配置仓库自上次成功运行 `52355999592` 以来仅修改 docs，但连续同候选失败无法继续归因于偶发抖动。
- 候选 jetty.log 仅 12 条 SYSLOG appender 连接错误（baseline 同样 12 条），无部署异常；候选 JFR 尾部 GC 最大约 37ms，无 12s 停顿，样本错误率 0%。
- 采取动作：在 `edidada/4.20` 单独提交 `0b76b11` 回退 `c562d57`（A/B 验证），已推送 `wiseism` 与 `origin`；不放宽门禁，重触发 `fork-perf.yml` 验证 `0b76b11`。若回退后通过，说明 `c562d57` 与 deploy 尾部存在隐藏关联，需重新设计注解缓存；若仍失败，则确认是 Runner/环境波动，可考虑恢复优化并另行处理压测样本量问题。
