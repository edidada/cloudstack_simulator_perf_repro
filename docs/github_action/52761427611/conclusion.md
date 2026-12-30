# GitHub Actions 运行 52761427611 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/52761427611
- 触发工作流：Fork Perf Verification
- 状态：`completed` / 结论：`failure`
- 创建时间：2026-12-30T13:37:43Z；更新时间：2026-12-30T14:03:28Z
- 配置提交：`41b000c`（41b000ca6c58c047a54c26eb89214c824e337561）

## Jobs 摘要

| Job | 状态 | 结论 | 异常步骤 |
| --- | --- | --- | --- |
| Bench (candidate) | completed | success | - |
| Bench (baseline) | completed | success | - |
| Compare & Gate | completed | failure | Compare results and enforce thresholds=failure |

## 备注

- 自动生成结论，人工分析可在本文件补充。

## 人工补充分析（CI 监控推进轮）

- 失败原因：`Bench (baseline)`、`Bench (candidate)` 均 `success`（候选 `d189e7a` 编译通过、四场景压测执行完成），仅 `Compare & Gate` 失败，原因是 `cluster_create_1000` 门禁未通过：p95 +37.24%（>+20%）、吞吐 -22.70%（降幅 >15%）；错误率 0.1%（1/1000失败，阈值内）。
- 关键指标：list_vms PASS（p95 -49.71%，吞吐 +59.50%）；deploy_vm PASS（p95 -86.92%，吞吐 +423.41%）；cluster_create_200 PASS（p95 -1.80%，吞吐 +13.34%，错误率 0%）；cluster_create_1000 FAIL（baseline p50/p95/p99 22.9s/40.6s/49.3s、5.14 台/s；candidate 30.0s/55.7s/65.4s、3.97 台/s、999 成功）。
- 错误样本：`cluster_create_1000` 1 个 `deployVirtualMachine` HTTP 530（errorcode 530，响应为空）。vmops 日志显示候选出现 4 次 ConsoleProxy 容量分配 NPE（CertUtils.generateV3Certificate:242）及次存储 VM 创建失败告警（基线为 0），但该现象在 `52652470635`/`52632899295` 等历史候选运行也存在，非本次新增提交引入。
- JFR：候选 JFR 覆盖 1000 场景末段约 85s，`queryJob` 轮询热点的 SocketRead 已由上一轮的 427.95s/4,116 次降至 `AsyncJobDaoImpl.updateLastPolled` 10.79s/273 次（总计 SocketRead 107.2s/1,617 次）；当前首要热点为 `CapacityManagerImpl$2.doInTransactionWithoutResult`（37.98s/147 次，基线 18.5s/153 次）与 Hikari `ConcurrentBag.borrow` 连接等待（5,438 次，基线 0 次），主要来自 `GenericDaoBase.findById/lockRow` 等并发数据库访问；总 ThreadPark 19,096（基线 9,349）。
- 结论与下一步：`d189e7a` 达到降低 async_job 轮询写放大目标，保留；`cluster_create_1000` 仍需进一步优化（容量行锁/连接池竞争、ActionEvent/UsageEvent/ItWork 等 DB 热点），下一步建议做连接池/容量锁优化或先单提交 A/B 评估 `24b6c0c` 是否影响容量锁热点，再触发新验证。
