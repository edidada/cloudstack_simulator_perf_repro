# GitHub Actions 运行 50590913537 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50590913537
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`（仅 Compare & Gate 门禁失败）
- 创建时间：2026-12-20T06:24:26Z；更新时间：2026-12-20T06:51:47Z
- 配置提交：`d38c450`（d38c450104297a6339e88ec7afa2357b11648b47）
- 基线：`apache/cloudstack@4.20`（`365da09`）
- 候选：`wiseism/cloudstack@edidada/4.20`（`a3ec9ed`，含第 1-3 轮共 12 个优化提交）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 结论与指标

- 基线与候选均完成编译、MySQL 初始化、Jetty 启动、Marvin 双 Zone 部署和压测（候选第 3 轮手工适配的 #13353/#13354 编译通过）。
- 8080 标准 API 登录与 Cookie 会话认证修复生效，API 请求已进入业务校验阶段，但两个压测场景的全部请求均因参数缺失返回 HTTP 431，因此没有有效延迟/吞吐数据：

| 场景 | baseline | candidate | 说明 |
| --- | --- | --- | --- |
| list_vms | success=0，error=200，error_rate=100%，throughput=0，p50/p95/p99=null | 同 baseline | `HTTP 431 (listVirtualMachines): "page" parameter is required when "pagesize" is specified` |
| deploy_vm | success=0，error=200，error_rate=100%，throughput=0，p50/p95/p99=null | 同 baseline | `HTTP 431 (deployVirtualMachine): More than 1 default Isolated networks are found for Account admin; please specify networkIds` |

- Compare & Gate 判定：两个场景的 p95、吞吐均缺少有效数据，baseline/candidate 错误率均为 100%（阈值 <=1%），门禁失败；暂无优化效果结论。

## 根因与修复

1. `bench_cloudstack_api.py` 调用 `listVirtualMachines` 时传了 `pagesize=500` 但缺少 `page` 参数；已补 `page=1`。
2. `advdualzone.cfg` 部署两个 Zone，各有一个默认 Isolated 网络；`deployVirtualMachine` 未指定 `networkids` 时会因存在多个默认 Isolated 网络报错；已让脚本通过 `listNetworks(zoneid=...)` 选择当前 Zone 的 Isolated（优先默认）网络，并传 `networkids`。
3. 修复已提交配置仓库并触发下一次验证（见 `docs/进度.md`）。

## 归档证据

- `run.json`：运行与步骤元数据
- `logs.txt.gz`：完整 job 日志
- `artifacts/perf-comparison.json`：门禁对比报告
- `artifacts/perf-baseline.json`、`artifacts/perf-candidate.json`：原始压测结果