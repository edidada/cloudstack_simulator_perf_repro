# GitHub Actions 运行 50611393351 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50611393351
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T10:07:31Z；更新时间：2026-12-20T10:31:21Z
- 配置提交：`ee4e03e`（ee4e03e538a7dedc08e3433bae0a5de2b976078f）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-20）

### 门禁结论

运行 [50611393351](https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50611393351) `completed` / `success`：Bench (baseline)、Bench (candidate)、Compare & Gate 全部成功。门禁阈值 p95 退化 <=20%、吞吐下降 <=15%、错误率 <=1%，两个场景均 **PASS**。

- 基线：`apache/cloudstack@4.20` `365da09`；候选：`wiseism/cloudstack@edidada/4.20` `698ac5f`。
- 配置提交：触发时 `ee4e03e`；jdk 11、Simulator profile、concurrency=16、warmup=15s、duration=45s、keep-alive 连接。

### 指标对比

| 场景 | 指标 | baseline | candidate | 变化 | 门禁 |
| --- | --- | ---: | ---: | ---: | --- |
| list_vms | p50 (ms) | 12.318 | 15.271 | +23.97% | 非门禁项 |
| list_vms | p95 (ms) | 79.544 | 38.144 | -52.05% | PASS (<=+20%) |
| list_vms | p99 (ms) | 133.961 | 69.600 | -48.04% | - |
| list_vms | 吞吐 (req/s) | 659.618 | 899.027 | +36.30% | PASS (下降<=15%) |
| list_vms | 错误率 | 0.000% | 0.000% | - | PASS (<=1%) |
| deploy_vm | p50 (ms) | 2651.113 | 2633.723 | -0.66% | 非门禁项 |
| deploy_vm | p95 (ms) | 8628.669 | 4846.361 | -43.83% | PASS (<=+20%) |
| deploy_vm | p99 (ms) | 13626.841 | 8183.687 | -39.94% | - |
| deploy_vm | 吞吐 (req/s) | 1.340 | 1.479 | +10.37% | PASS (下降<=15%) |
| deploy_vm | 错误率 | 0.000% | 0.000% | - | PASS (<=1%) |

list_vms 成功请求 29736 -> 40517；deploy_vm 成功请求 75 -> 76。

### JFR 热点分析

- JFR 时长：baseline 466s（10:22:56-10:30:42 UTC），candidate 441s（10:21:04-10:28:25 UTC）；benchmark 窗口与 perf.json 时间对应。
- 日志滚动锁显著下降：baseline `list_vms` 窗口 `RollingFileManager.checkRollover` 324 次/18.7s（最长 185ms），candidate 仅 2 次/约 0s；baseline `deploy_vm` 窗口 391 次/22.0s，candidate 55 次/0.8s。说明 `698ac5f` 降低 API 热路径日志级别有效降低了同步 RollingFile 锁竞争。
- 候选当前主瓶颈转移：`list_vms` 窗口 `JavaMonitorEnter` 共 15297 次/281.3s，其中 15157 次/278.9s 为 `ConcurrentHashMap.compute -> Caffeine LoadingCache.get -> LazyCache.get line 42 -> ConfigDepotImpl.getConfigStringValue -> ApiServer.checkCommandAvailable`，来自 `ApiAllowedSourceCidrList.valueIn(accountId)` 的 Account scope 查询。缺失配置返回 null 时 Caffeine 不缓存，高并发下每请求重复 compute 并串行化在同一 key 锁上；baseline 因 `checkRollover` 锁掩盖了该竞争（list 窗口仅 278 次/4.4s）。
- `deploy_vm` 窗口候选监控竞争 243 次/5.3s，主要是 `DirectAgentAttache` 调度锁（约 3.1s）、`checkRollover` 55 次/0.8s、同一 Config cache 18 次/0.3s；GC pause 15 次/470.6ms（基线 17 次/478.5ms），无明显 GC 差异。

### 下一步建议

候选已通过本轮全部门禁，保留 `698ac5f` 作为已验证基线。下一轮低风险优化建议：在 `LazyCache`/`ConfigDepotImpl` 中缓存缺失配置的哨兵值（保持 30s TTL 语义），或为 `ConfigKey.valueIn` 增加默认值快速路径，消除 `ApiAllowedSourceCidrList` 等缺失 Account scope 配置的每请求 compute 锁竞争；随后用 JFR 复测确认 list_vms 仍有提升空间。另可关注 `deploy_vm` 的 `DirectAgentAttache` 锁和 `ACCESSLOGGER` 同步审计日志。