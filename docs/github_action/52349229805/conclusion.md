# Run 52349229805 结论

- 运行：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52349229805
- 状态：failure（Compare & Gate 未通过），Bench baseline/candidate 均 success
- 基线：apache/cloudstack@4.20 `dbc2bd368cfabeb2e8bde92b4525027494f7c495`
- 候选：wiseism/cloudstack@edidada/4.20 `99448fd9198afd95db41160dd2f5b2cf84367bef`

## 指标

| 场景 | 版本 | p50 (ms) | p95 (ms) | p99 (ms) | 吞吐 (rps) | 错误率 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| list_vms | baseline | 11.017 | 58.554 | 93.697 | 837.432 | 0% |
| list_vms | candidate | 22.077 | 35.583 | 50.053 | 694.385 | 0% |
| deploy_vm | baseline | 2163.305 | 22482.959 | 34426.296 | 1.144 | 0% |
| deploy_vm | candidate | 2947.949 | 7542.984 | 11942.223 | 1.275 | 0% |

- `list_vms`：p95 -39.23%（PASS），错误率 0%（PASS），吞吐 -17.08%（FAIL，阈值下降 <=15%）。吞吐与平均延迟对应（16 并发 / 平均 23.0ms），本轮候选 `list_vms` 整体分布比上轮偏慢（上轮候选 p50 15.331ms、p95 24.795ms、998.353rps）。
- `deploy_vm`：p95 -66.45%（PASS），吞吐 +11.45%（PASS），错误率 0%（PASS）；p50 +36.29%，但尾部明显改善。
- JFR（候选）：执行样本 6414，正则 Pattern 匹配约 595 样本（~9.3%），`StringLatin1.hashCode` 265、`HashMap.getNode` 207、`ConcurrentHashMap.get` 117、`ZipFile.getZipEntry` 114（基线 39）。整体观察与上一轮相当，未发现由 `99448fd` 引入的明确新热点。

## 判断与动作

- 失败项只有 `list_vms` 吞吐下降 17.08%，超出 15% 门禁 2.08 个百分点；p95/p99 大幅改善且错误率为 0，`deploy_vm` 全部通过，疑似托管 Runner 波动与参考运行噪声，而非确定性回归。
- 保持门禁阈值不变，不修改代码；已重新触发 `workflow_dispatch`（运行 `52355999592`）复测，等待结果确认是否可复现。
- 风险：若复测仍出现 `list_vms` 吞吐下降，则需排查 `list_vms` 平均延迟升高来源（重点候选 JFR 中正则匹配、ZipFile 查找和 HashMap 查找路径），必要时回退 `99448fd` 或做针对性优化。
