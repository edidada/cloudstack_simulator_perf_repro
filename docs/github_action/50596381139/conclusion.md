# GitHub Actions 运行 50596381139 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50596381139
- 触发工作流：Fork Perf Verification（`workflow_dispatch`）
- 状态：`completed` / 结论：`failure`（仅 Compare & Gate 门禁失败）
- 创建时间：2026-12-20T07:26:24Z；更新时间：2026-12-20T07:47:55Z
- 配置提交：`d12578f`；基线：`apache/cloudstack@4.20`（`365da09`）；候选：`wiseism/cloudstack@edidada/4.20`（`56b0adb`）
- Jobs：`Bench (baseline)` success、`Bench (candidate)` success、`Compare & Gate` failure

## 指标对比

| 场景 | 版本 | 请求数 | 错误率 | 吞吐 (rps) | p50 (ms) | p95 (ms) | p99 (ms) | max (ms) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `list_vms` | baseline | 38085 | 0.000% | 844.932 | 18.180 | 34.664 | 46.358 | 98.447 |
| `list_vms` | candidate | 45367 | 0.000% | 1006.678 | 9.426 | 47.572 | 76.579 | 181.998 |
| `deploy_vm` | baseline | 79 | 0.000% | 1.451 | 2751.529 | 3304.713 | 8395.212 | 12934.145 |
| `deploy_vm` | candidate | 71 | 0.000% | 1.307 | 2661.244 | 12005.696 | 13768.035 | 17009.066 |

## 门禁检查

| 场景 | 检查项 | 结果 | 说明 |
| --- | --- | --- | --- |
| `list_vms` | status / 错误率 / 吞吐 | PASS | 0 错误；吞吐 +19.14% |
| `list_vms` | p95 | FAIL | +37.24%（阈值 <= +20%） |
| `deploy_vm` | status / 错误率 / 吞吐 | PASS | 0 错误；吞吐 -9.92%（阈值 <= 15%） |
| `deploy_vm` | p95 | FAIL | +263.29%（阈值 <= +20%） |

## 结论与分析

- 预部署网络修复生效：`deploy_vm` 两个 job 均完成 0 错误压测并产出有效指标，预部署创建默认网络后显式传 `networkids` 的方案可用。
- 候选 `list_vms` 中位延迟下降约 48%、吞吐提升约 19%，说明既有优化有效；但 p95/p99 尾部变差，门禁失败。`deploy_vm` p50 基本持平（-3.3%），p95/p99 尾部显著变长。
- JFR 核对（`cloudstack-perf.jfr`）：
  - `list_vms` 期间候选 Java 执行采样 2120 vs 基线 3837，`deploy_vm` 期间 962 vs 1684，候选 CPU 热点更少。
  - `LazyCache.get` 锁等待从基线约 516.7s 降至候选约 7.6s，角色权限缓存优化收益明显。
  - 两者 GC 暂停次数/时长接近（基线 117 次共 2242ms、最大 93.7ms；候选 118 次共 1819ms、最大 111.0ms），GC 不是尾部劣化主因；`jetty.log` 仅启动期 SYSLOG appender 连接错误，压测窗口无业务 ERROR/WARN。
- 根因判断：压测脚本原先每次请求使用 `urllib.request.urlopen`，未复用 HTTP 长连接（每次新建 TCP 连接）；候选吞吐推高到 1006 rps 后连接建立/端口与客户端线程开销放大，造成 p95 尾部抖动；`deploy_vm` 样本仅 71/79 次且托管 Runner 噪声较大，尾部指标波动明显。本轮先修复压测客户端连接复用，再重新验证基线与候选。

## 已采取动作

- 修复 `scripts/bench_cloudstack_api.py`：`CloudStackClient` 改用 `http.client` 的线程本地持久化 keep-alive 连接（POST login 参数仍在 query 串、body 为空，保留 Cookie 回传与错误处理；连接被服务端关闭时自动重连重试一次），并在 perf.json meta 中记录 `connection_mode=keep-alive`。
- 同步更新 `docs/详细设计.md` 并触发下一轮 Fork Perf Verification 验证。
- 本目录归档 `run.json`、`logs.txt.gz`、`artifacts/perf-{baseline,candidate,comparison}.json`；完整 JFR 体积较大（约 190MB）保留在 Actions artifact（`perf-baseline.zip`/`perf-candidate.zip`），不纳入 Git。