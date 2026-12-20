# GitHub Actions 运行 50582562210 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50582562210
- 状态：`completed` / 结论：`failure`
- 配置提交：`36e6c1c`
- Jobs：
  - `Bench (baseline)`：`failure`，失败步骤 `Run API benchmark`
  - `Bench (candidate)`：`failure`，失败步骤 `Run API benchmark`
  - `Compare & Gate`：`skipped`

## 结论

基线与候选均已完成编译、启动和 Marvin 部署，但压测 `login` 返回：

`HTTP 432 (command=login): Invalid request, no command sent`

根因：CloudStack `ApiServer` 只从 URI 查询串解析命令参数，而 `login` 要求 HTTP POST；脚本最初把参数放在 POST body 中。已修复 `scripts/bench_cloudstack_api.py`，POST 时将参数放在 query string、body 留空（提交 `36e6c1c`）。未产出性能指标。

## 证据

- 完整日志：`logs.txt.gz`
- 关键错误行：`[bench] 致命错误: HTTP 432 (command=login) ... no command sent`