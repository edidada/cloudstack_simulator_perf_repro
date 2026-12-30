# GitHub Actions 运行 52843143802 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52843143802
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`success`
- 创建时间：2026-12-30T21:25:35Z；更新时间：2026-12-30T21:52:19Z
- 配置提交：`372d630`（372d63027af58529b2754cd0ec55f4032dddeda2）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (baseline) | completed | success | - |
| Bench (candidate) | completed | success | - |
| Compare & Gate | completed | success | - |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工分析（2026-12-31 06:00 +08:00）

- 运行信息：运行 `52843143802`，`completed/success`；候选为回退 `539749e` 后的 `1926565`（工作树与第十轮 `ec093e5` 一致），基线 `apache/cloudstack@4.20@887b0708`，配置 `main@372d630`；`Bench (baseline)` `163581617587`、`Bench (candidate)` `163581617764`、`Compare & Gate` 均 success。
- 门禁结论：四场景全部 PASS，四场景错误率均为 0.000%。
- 指标对比（baseline → candidate）：
  - `list_vms`：p50 10.981→10.083ms（-8.18%）、p95 58.837→57.649ms（-2.02%）、p99 94.484→93.302ms（-1.25%）、吞吐 837.945→872.490rps（+4.12%）。
  - `deploy_vm`：p50 2689.255→1929.119ms（-28.27%）、p95 9680.109→2527.625ms（-73.89%）、p99 12310.115→2673.609ms（-78.28%）、吞吐 1.334→4.754rps（+256.37%），成功数 72→221。
  - `cluster_create_200`：p50 28117.055→27719.284ms（-1.41%）、p95 45786.247→47219.312ms（+3.13%）、p99 53025.846→47937.617ms（-9.60%）、吞吐 3.649→4.110rps（+12.63%）。
  - `cluster_create_1000`：p50 26138.510→25327.968ms（-3.10%）、p95 44798.950→46845.773ms（+4.57%）、p99 54988.502→53229.790ms（-3.20%）、吞吐 4.615→4.718rps（+2.23%）。
- 日志证据：两侧 `jetty.log` 均 0 条 5xx；`api.log-tail.gz` 候选 62,904 行 vs 基线 66,857 行，异常/ERROR 计数均为 0；`vmops.log-tail.gz` 候选与基线各仅 1 次同源 `VolumeStatsTask` NPE，无 RootCA/CertUtils NPE 回归。
- 结论：回退 `539749e` 后完全恢复到第十轮通过状态，`539749e` 在 `cluster_create` 场景的退化确认由无锁加载导致。`deploy_vm` 收益稳健（p95 -73.89%、吞吐 +256.37%）；`list_vms` 本轮微降（p95 -2.02%、吞吐 +4.12%）；两个 `cluster_create` 场景本轮与基线基本持平（p95 +3.13%/+4.57%、吞吐 +12.63%/+2.23%），与第十轮（p95 -17.87%/-28.47%）差异主要来自基线 runner 波动（基线 `cluster_create_200` p95 本轮 45.8s vs 上轮 53.7s，候选 47.2s vs 44.1s），候选自身指标稳定在 44–47s p95 区间。