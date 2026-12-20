# GitHub Actions 运行 50587901621 结论

- 运行链接：https://github.com/wiseism/cloudstack_simulator_perf_repro/actions/runs/50587901621
- 状态：`completed` / 结论：`failure`
- 配置提交：`42a6852`
- Jobs：
  - `Bench (baseline)`：`failure`，失败步骤 `Run API benchmark`
  - `Bench (candidate)`：`failure`，失败步骤 `Run API benchmark`
  - `Compare & Gate`：`skipped`

## 结论

基线与候选均编译、启动、Marvin 部署成功，`login` 成功（8080 修复生效），但后续会话认证失败：

- `list_vms`：`success=0 error=200 throughput=0.0 rps p95=None`

- `deploy_vm`：`listZones` 报 `HTTP 401 ... unable to verify user credentials and/or request signature`

根因：CloudStack 默认 `api.sessionkey.check.locations=CookieAndParameter`，除 URL 参数 `sessionkey` 外，还要求请求携带登录响应 `Set-Cookie` 下发的 `JSESSIONID` 与 `sessionkey` Cookie；原压测脚本未保存/回传 Cookie。已修复脚本解析并携带 Cookie（提交 `d38c450`），本地 mock 验证通过。未产出有效性能指标。

## 证据

- 完整日志：`logs.txt.gz`
- 关键错误行：`场景 list_vms 完成: success=0 error=200`、`HTTP 401 (command=listZones)`