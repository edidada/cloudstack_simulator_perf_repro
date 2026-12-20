# GitHub Actions 运行 50650857816 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50650857816
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-20T16:32:45Z；更新时间：2026-12-20T16:59:48Z
- 配置提交：`7696495`（7696495073af96c5e8c520f358f1869cf9632442）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 日志关键错误行（自动摘录）

- `Compare & Gate	Compare results and enforce thresholds	2026-12-20T16:59:45.4372391Z ##[error]Process completed with exit code 1.`

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-21）

### 门禁结论

运行 [50650857816](https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50650857816) completed / ailure：Bench (baseline)、Bench (candidate) 成功，Compare & Gate 失败，唯一未通过项为 deploy_vm p95 退化 +206.44%。基线 pache/cloudstack@4.20@365da09，候选 wiseism/cloudstack@edidada/4.20@9c4691c（第 17 轮提交，实际只修改未生效的 server/conf/log4j-cloud.xml.in），配置 7696495。

### 指标对比

| 场景 | 指标 | baseline | candidate | 变化 | 门禁 |
| --- | --- | ---: | ---: | ---: | --- |
| list_vms | p50 (ms) | 16.317 | 9.092 | -44.28% | 非门禁项 |
| list_vms | p95 (ms) | 93.971 | 15.585 | -83.42% | PASS |
| list_vms | p99 (ms) | 153.674 | 23.726 | -84.56% | - |
| list_vms | 吞吐 (req/s) | 535.904 | 1656.643 | +209.13% | PASS |
| list_vms | 错误率 | 0.000% | 0.000% | - | PASS |
| deploy_vm | p50 (ms) | 2905.397 | 2371.778 | -18.37% | 非门禁项 |
| deploy_vm | p95 (ms) | 3861.730 | 11833.912 | +206.44% | FAIL |
| deploy_vm | p99 (ms) | 4805.190 | 12274.306 | +155.44% | - |
| deploy_vm | 吞吐 (req/s) | 1.369 | 1.331 | -2.78% | PASS |
| deploy_vm | 错误率 | 0.000% | 0.000% | - | PASS |

list_vms 成功请求 24158 -> 74641；deploy_vm 成功请求 80 -> 72；两侧均 0 错误。

### JFR 与日志分析

- 运行日志时间窗：candidate list 16:49:34-16:50:34、deploy 16:50:34-16:52:12 UTC；baseline list 16:56:46-16:57:46、deploy 16:57:46-16:59:21 UTC。
- candidate list 窗口吞吐与延迟大幅改善，但候选 deploy_vm 出现约 6 个 12s 级长尾请求（p95/p99 均被拉高），且 JFR 竞争总量并未升高：candidate deploy 窗口 JavaMonitorEnter 387 次/7.87s，低于 baseline 660 次/16.77s；candidate DirectAgentAttache.scheduleFromQueue/isClosed 约 3.7s，baseline 约 8.5s；candidate JDBC prepareStatement 0.53s，baseline 1.25s。判断 deploy_vm p95 失败主要来自 Simulator/Runner 长尾抖动，而非代码逻辑回退（p50 反而改善 18.37%、错误率 0%）。
- 关键发现：第 17 轮 9c4691c 修改了 server/conf/log4j-cloud.xml.in，但管理服务器实际通过 client/pom.xml 的 log4j2.configurationFile=log4j-cloud.xml 加载 client/conf/log4j-cloud.xml.in 过滤后的配置；JFR 中 candidate 仍有 RollingFileManager.checkRollover 竞争（list 40 次/0.57s，deploy 77 次/1.10s），证实该提交未生效。同时 candidate list 窗口出现 NativePRNG.implNextBytes 锁等待 148 次/2.73s。

### 采取动作与下一步

- didada/4.20 提交 8b7ae1c 回退未生效的 server/conf 日志异步改动，提交 895a4a0 将相同的 Async 包装器（ASYNC-FILE、ASYNC-APISERVER，ufferSize=8192）应用到实际生效的 client/conf/log4j-cloud.xml.in，保留原过滤器、格式与告警/审计 logger 语义；已推送 wiseism/cloudstack@edidada/4.20。
- 已重新触发 ork-perf.yml，新运行 [50655422336](https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50655422336)（配置 7c48d8f，候选 895a4a0，当前 in_progress）。
- 下一步：等待新运行验证日志异步化是否消除 RollingFileManager 锁竞争并稳定 deploy_vm p95；若 deploy_vm 长尾仍偶发失败，再定位 Simulator 异步任务长尾原因，不建议通过放宽门禁阈值规避。