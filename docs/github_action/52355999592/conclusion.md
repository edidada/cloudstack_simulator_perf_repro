# GitHub Actions 运行 52355999592 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52355999592
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-28T18:15:43Z；更新时间：2026-12-28T18:42:05Z
- 配置提交：`203e7c5`（203e7c590746076f4b03c1073c6c662f9c00f0ca）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析

- 基线：apache/cloudstack@4.20 `dbc2bd368cfabeb2e8bde92b4525027494f7c495`
- 候选：wiseism/cloudstack@edidada/4.20 `99448fd9198afd95db41160dd2f5b2cf84367bef`
- 门禁：`passed: true`（p95 退化 <=20%、吞吐下降 <=15%、错误率 <=1%）

| 场景 | 版本 | p50 (ms) | p95 (ms) | p99 (ms) | 吞吐 (rps) | 错误率 | 成功数 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| list_vms | baseline | 22.281 | 50.170 | 85.617 | 641.697 | 0% | 28927 |
| list_vms | candidate | 17.814 | 29.777 | 39.492 | 856.372 | 0% | 38610 |
| deploy_vm | baseline | 2870.492 | 7397.536 | 9243.817 | 1.393 | 0% | 75 |
| deploy_vm | candidate | 2848.273 | 4140.382 | 4163.793 | 1.527 | 0% | 80 |

- `list_vms`：p50 -20.05%、p95 -40.65%、p99 -53.87%、吞吐 +33.45%，错误率 0%。
- `deploy_vm`：p50 -0.77%、p95 -44.03%、p99 -54.96%、吞吐 +9.62%，错误率 0%。
- 结论：候选 `99448fd` 复测通过，前次 `52349229805` 的 `list_vms` 吞吐下降未复现；两项场景延迟尾部与吞吐均优于基线，保留当前候选与门禁阈值。
