# GitHub Actions 运行 50581215850 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50581215850
- 状态：`completed` / 结论：`cancelled`
- 配置提交：`36e6c1c`
- Jobs：
  - `Bench (candidate)`：`failure`，失败步骤 `Build CloudStack with Simulator profile`
  - `Bench (baseline)`：`cancelled`，取消步骤 `Start CloudStack Management Server (Simulator)`
  - `Compare & Gate`：`cancelled`（未执行）

## 结论

候选侧编译失败：`MockAccountManagerImpl` 缺少 #12973 新增接口 `refreshRoleCheckersCacheOnPermissionsChange` 的实现。随后提交 `f7a6482` 补齐 mock 方法并取消本次运行，未进入压测阶段，无性能指标。

## 日志

- 取消运行后 `gh run view --log` 返回空，GitHub API 未提供可用日志，见 `logs-unavailable.txt`。