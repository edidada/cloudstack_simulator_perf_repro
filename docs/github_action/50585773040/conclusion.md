# GitHub Actions 运行 50585773040 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50585773040
- 状态：`completed` / 结论：`failure`
- 配置提交：`4b008df`
- Jobs：
  - `Bench (baseline)`：`failure`，失败步骤 `Run API benchmark`
  - `Bench (candidate)`：`failure`，失败步骤 `Run API benchmark`
  - `Compare & Gate`：`skipped`

## 结论

基线与候选均编译成功，Marvin `deployDataCenter.py -i setup/dev/advdualzone.cfg` 部署成功（约 4.5 分钟），但压测 `login` 返回 `Internal Server Error`。

根因：压测访问了 8096 integration API；该接口直接以系统账号处理管理命令，不支持 login 会话认证。修复工作流与压测脚本默认 endpoint 为 8080 标准 API（`http://127.0.0.1:8080/client/api`），同步更新设计文档（提交 `42a6852`）。未产出性能指标。

## 证据

- 完整日志：`logs.txt.gz`
- 关键错误行：`[bench] 致命错误: API login 失败: Internal Server Error`