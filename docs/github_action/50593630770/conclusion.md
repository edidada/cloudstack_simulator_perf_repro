# GitHub Actions 运行 50593630770 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50593630770
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-20T06:55:26Z；更新时间：2026-12-20T07:21:52Z
- 配置提交：`0413a96`；候选提交：`a3ec9ed`（`edidada/4.20`）

## Jobs 摘要

| Job | 状态 | 结论 | 说明 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | failure | 编译、部署成功；`list_vms` 成功，`deploy_vm` 前置发现失败 |
| Bench (candidate) | completed | failure | 编译、部署成功；`list_vms` 成功，`deploy_vm` 前置发现失败 |
| Compare & Gate | completed | skipped | bench 失败未执行 |

## 压测结果

### list_vms（有效）

| 指标 | baseline (`365da09`) | candidate (`a3ec9ed`) |
| --- | ---: | ---: |
| 请求数 / 成功率 | 22203 / 100% | 32398 / 100% |
| 吞吐 (rps) | 492.333 | 718.739 |
| p50 (ms) | 21.110 | 21.112 |
| p95 (ms) | 92.821 | 41.652 |
| p99 (ms) | 144.187 | 58.952 |
| max (ms) | 354.572 | 158.041 |

`list_vms` 的 `page=1` 修复生效，首次产出有效压测数据；候选吞吐提升约 46%，p95/p99 明显下降（仍为单次托管 Runner 对比，需结合后续运行复核）。

### deploy_vm（失败）

- 原因：`advdualzone.cfg` 为双 Advanced Zone；Marvin 部署后两个 Zone 内均尚未创建 Isolated 网络，压测脚本前置发现调用 `listNetworks(zoneid=...)` 返回空，直接报 `Zone <id> 下没有可用网络（listNetworks 为空）`。
- 修复：`discover_deploy_params` 在网络为空时先串行执行一次不带 `networkids` 的 `deployVirtualMachine`，由 CloudStack 自动创建默认 Isolated 网络，随后销毁该预热 VM，再查询 `listNetworks` 并以该网络显式传 `networkids` 给正式 worker，避免并发首次部署同时创建多个默认网络再次触发 “More than 1 default Isolated networks”。
- 代码改动已推送到配置仓库 main；同时本轮移植上游 #13474 到 `edidada/4.20@56b0adb`，已触发下一次验证。

## 日志与产物

- `logs.txt.gz`：完整运行日志
- `run.json`：运行与 jobs 元数据
- `artifacts/perf-baseline.json`、`artifacts/perf-candidate.json`：原始压测结果