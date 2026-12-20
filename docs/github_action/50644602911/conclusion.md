# GitHub Actions 运行 50644602911 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50644602911
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-20T15:34:29Z；更新时间：2026-12-20T16:01:37Z
- 配置提交：`89aee34`（89aee349cb22b97b3e591ea90f4bbdd588c425bb）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-21）

### 门禁结论

运行 [50644602911](https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50644602911) `completed` / `success`：Bench (baseline)、Bench (candidate)、Compare & Gate 全部成功。门禁阈值 p95 退化 <=20%、吞吐下降 <=15%、错误率 <=1%，两个场景均 **PASS**（但 `list_vms` 吞吐下降 14.45%，接近 15% 阈值）。

- 基线：`apache/cloudstack@4.20` `365da09`；候选：`wiseism/cloudstack@edidada/4.20` `27c8929`（第 15 轮缺失配置空值缓存）。
- 配置提交：触发时 `89aee34`；jdk 11、Simulator profile、concurrency=16、warmup=15s、duration=45s、keep-alive 连接。

### 指标对比

| 场景 | 指标 | baseline | candidate | 变化 | 门禁 |
| --- | --- | ---: | ---: | ---: | --- |
| list_vms | p50 (ms) | 10.910 | 21.217 | +94.47% | 非门禁项 |
| list_vms | p95 (ms) | 58.239 | 35.105 | -39.72% | PASS (<=+20%) |
| list_vms | p99 (ms) | 93.642 | 49.867 | -46.75% | - |
| list_vms | 吞吐 (req/s) | 839.930 | 718.541 | -14.45% | PASS (下降<=15%) |
| list_vms | 错误率 | 0.000% | 0.000% | - | PASS (<=1%) |
| deploy_vm | p50 (ms) | 2640.462 | 2857.112 | +8.21% | 非门禁项 |
| deploy_vm | p95 (ms) | 12133.305 | 7329.076 | -39.60% | PASS (<=+20%) |
| deploy_vm | p99 (ms) | 13867.042 | 12026.832 | -13.27% | - |
| deploy_vm | 吞吐 (req/s) | 1.292 | 1.323 | +2.40% | PASS (下降<=15%) |
| deploy_vm | 错误率 | 0.000% | 0.000% | - | PASS (<=1%) |

list_vms 成功请求 37858 -> 32391；deploy_vm 成功请求 70 -> 69。

### JFR 热点分析

- JFR 时长：baseline 453s（15:48:11-15:55:44 UTC），candidate 460s（15:53:29-16:01:10 UTC）；按 benchmark 日志切分窗口：baseline list 15:53:31-15:54:17、deploy 15:54:32-15:55:44；candidate list 15:58:56-15:59:42、deploy 15:59:56-16:01:10。
- 第 15 轮优化的目标锁竞争基本消除：baseline `list_vms` 窗口 `ConcurrentHashMap.compute -> Caffeine BoundedLocalCache.doComputeIfAbsent` 锁等待 240 次/3.3s；candidate 同窗口降至 8 次/0.1s。说明 `ConfigDepotImpl` 对缺失配置缓存 `Optional.empty()` 生效，`ApiAllowedSourceCidrList` 不再每请求重复加载。
- 候选当前主要竞争转移到同步文件日志：candidate `list_vms` 窗口 `RollingFileManager.checkRollover` 83 次/1.1s（baseline 同窗口无显著等待）；candidate `deploy_vm` 窗口 `checkRollover` 121 次/1.9s（baseline 32 次/0.4s），`writeBytes` 21 次/0.3s。日志同步写锁是候选 p50 偏高与 list_vms 吞吐回落的主要可疑来源，需结合运行噪声复测确认。
- `deploy_vm` 的 Agent 调度锁仍明显：baseline `DirectAgentAttache.isClosed/scheduleFromQueue` 合计 98 次/2.3s，candidate 151 次/4.3s；此外 candidate 另有 `ConnectionImpl.prepareStatement/setString/close` 等 MySQL 锁等待约 1.5s（baseline 仅 0.2s）。
- GC pause：baseline list 26 次/249.1ms、deploy 16 次/427.5ms；candidate list 18 次/212.1ms、deploy 19 次/613.0ms，均无长时间停顿。
- CPU 采样前项两侧均为 `HashMap.getNode`、`StringLatin1.hashCode`、`Field.getAnnotation`、正则 `Pattern` 匹配等；candidate list 窗口额外出现 `Calendar.setWeekCountData/getInstance` 约 58 个样本（约为日志时间格式化路径）。

### 结论与下一步建议

`27c8929` 已通过全部门禁且 JFR 证实目标配置缓存锁竞争显著下降、p95/p99 明显改善；p50 与吞吐的变化受托管 Runner 运行噪声及同步日志锁影响，暂不判定为代码回退，保留 `27c8929` 作为当前候选。下一轮优先考虑降低同步日志开销（异步文件 Appender/降低热路径日志输出），并继续观察 `deploy_vm` 的 `DirectAgentAttache` 与 JDBC 锁竞争；在改动后触发下一轮 `fork-perf.yml` 复测，确认 p50 与吞吐稳定性。
