#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CloudStack Simulator API 并发压测脚本（仅依赖 Python 标准库）。

用途：在 CloudStack Simulator（AIO，标准 API 端口 8080；8096 为 integration API）启动并部署好 Zone 之后，
按固定并发与持续时间对 Management Server API 施压，输出统一的 JSON 结果，
供 scripts/compare_perf.py 做基线与候选版本对比。

场景：
  - list_vms : 并发调用 listVirtualMachines（读路径 / DB 查询 / API 序列化）
  - deploy_vm: 并发 deployVirtualMachine -> 等待 async job -> destroyVirtualMachine(expunge)
               端到端耗时只统计“部署请求发出 -> 部署 async job 完成”，销毁清理不计入耗时。
  - cluster_create_<N>: 批量创建集群场景。一次性提交 N 台（默认 200、1000，可用 --cluster-sizes 覆盖）
               并发 deployVirtualMachine 请求，统计整批 VM 全部就绪（async job 完成）的总耗时、
               批量交付速率（台/秒）、API 受理耗时（全部请求拿到 jobid 的时间）与单台端到端延迟分布；
               该场景用于对标 AWS RunInstances 资源令牌桶（1000 台突发）与阿里云弹性供应组（≤1000 台）
               的批量创建体验。该场景不销毁已创建 VM，下一规模会在同一批存活 VM 之上继续叠加。

认证：标准 API 8080 的 login 命令获取 sessionkey，并保留登录响应下发的 JSESSIONID/sessionkey Cookie；后续请求同时携带 sessionkey 查询参数与 Cookie。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as _dt
import http.client
import itertools
import json
import math
import os
import sys
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple


class ApiError(RuntimeError):
    """CloudStack API 返回错误或 HTTP/网络异常。"""


class CloudStackClient:
    def __init__(self, endpoint: str, timeout: float = 120.0) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.timeout = timeout
        self.sessionkey: Optional[str] = None
        self.cookies: Dict[str, str] = {}
        parsed = urllib.parse.urlsplit(self.endpoint)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("不支持的 endpoint: %s" % endpoint)
        self._scheme = parsed.scheme
        self._host = parsed.hostname
        self._port = parsed.port or (443 if parsed.scheme == "https" else 80)
        self._base_path = parsed.path or "/"
        self._local = threading.local()

    def login(self, username: str, password: str) -> Dict[str, Any]:
        data = self._request(
            {"command": "login", "username": username, "password": password},
            use_session=False,
            method="POST",
        )
        payload = _unwrap(data, "login")
        key = payload.get("sessionkey")
        if not key:
            raise ApiError("login 响应中没有 sessionkey: %r" % (data,))
        self.sessionkey = str(key)
        return payload

    def call(self, command: str, **params: Any) -> Dict[str, Any]:
        query: Dict[str, Any] = {"command": command}
        for k, v in params.items():
            if v is not None:
                query[k] = v
        return self._request(query, use_session=True)

    def list_items(self, command: str, item_key: str, **params: Any) -> List[Dict[str, Any]]:
        data = self.call(command, **params)
        payload = _unwrap(data, command)
        items = payload.get(item_key)
        if items is None:
            return []
        return items if isinstance(items, list) else [items]

    def _new_connection(self) -> http.client.HTTPConnection:
        if self._scheme == "https":
            return http.client.HTTPSConnection(self._host, self._port, timeout=self.timeout)
        return http.client.HTTPConnection(self._host, self._port, timeout=self.timeout)

    def _close_connection(self) -> None:
        conn = getattr(self._local, "conn", None)
        if conn is not None:
            try:
                conn.close()
            except Exception:  # noqa: BLE001
                pass
        self._local.conn = None

    def _request(self, params: Dict[str, Any], use_session: bool, method: str = "GET") -> Dict[str, Any]:
        query: Dict[str, Any] = dict(params)
        query.setdefault("response", "json")
        if use_session:
            if not self.sessionkey:
                raise ApiError("尚未登录，无法调用 API")
            query["sessionkey"] = self.sessionkey
        encoded = urllib.parse.urlencode(query)
        headers = {"Accept": "application/json", "User-Agent": "cs-fork-perf/1.0"}
        if self.cookies:
            headers["Cookie"] = "; ".join("%s=%s" % item for item in self.cookies.items())
        # CloudStack ApiServer 只从请求 URI 的查询串解析参数，POST 也不会读取表单 body；
        # 但 login 又要求 HTTP 方法为 POST，因此 POST 时参数仍放在 URL 上，body 留空。
        path = "%s?%s" % (self._base_path, encoded)
        cmd = params.get("command")
        status = 0
        raw = b""
        set_cookies: List[str] = []
        last_exc: Optional[BaseException] = None
        for attempt in range(2):
            conn = getattr(self._local, "conn", None)
            if conn is None:
                conn = self._new_connection()
                self._local.conn = conn
            try:
                if method == "POST":
                    conn.request("POST", path, body=b"", headers=headers)
                else:
                    conn.request("GET", path, headers=headers)
                resp = conn.getresponse()
                status = resp.status
                set_cookies = resp.headers.get_all("Set-Cookie") or []
                raw = resp.read()
                if resp.will_close:
                    self._close_connection()
                break
            except (http.client.HTTPException, OSError) as exc:
                last_exc = exc
                # 复用的 keep-alive 连接可能已被服务端关闭，丢弃后重试一次。
                self._close_connection()
                if attempt == 0:
                    continue
                raise ApiError("请求异常 (command=%s): %s" % (cmd, exc)) from exc
        else:
            raise ApiError("请求异常 (command=%s): %s" % (cmd, last_exc))
        if status >= 400:
            body = raw.decode("utf-8", "replace")[:500]
            raise ApiError("HTTP %s (command=%s): %s" % (status, cmd, body))
        # 会话认证默认要求 JSESSIONID 与 sessionkey 同时在 Cookie 中（CookieAndParameter），
        # 登录响应通过 Set-Cookie 下发，后续请求必须带回。
        for set_cookie in set_cookies:
            pair = set_cookie.split(";", 1)[0]
            if "=" in pair:
                name, value = pair.split("=", 1)
                self.cookies[name.strip()] = value.strip()
        try:
            data = json.loads(raw.decode("utf-8", "replace"))
        except Exception as exc:  # noqa: BLE001
            raise ApiError(
                "响应不是合法 JSON (command=%s): %r" % (cmd, raw[:200])
            ) from exc
        if not isinstance(data, dict):
            raise ApiError("响应格式异常 (command=%s): %r" % (cmd, data))
        if isinstance(data.get("errorresponse"), dict):
            err = data["errorresponse"]
            raise ApiError(
                "API %s 失败: errorcode=%s errortext=%s"
                % (cmd, err.get("errorcode"), err.get("errortext"))
            )
        if isinstance(data.get("error"), dict):
            err = data["error"]
            raise ApiError(
                "API %s 失败: %s" % (cmd, err.get("description") or err)
            )
        return data


def _unwrap(data: Dict[str, Any], command: str) -> Dict[str, Any]:
    key = "%sresponse" % command.lower()
    payload = data.get(key, data)
    if isinstance(payload, dict) and ("errorcode" in payload or "errortext" in payload):
        raise ApiError(
            "API %s 失败: errorcode=%s errortext=%s"
            % (command, payload.get("errorcode"), payload.get("errortext"))
        )
    return payload if isinstance(payload, dict) else {}


def wait_async_job(
    client: CloudStackClient, jobid: str, timeout: float = 180.0, interval: float = 0.5
) -> Dict[str, Any]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        data = client.call("queryAsyncJobResult", jobid=jobid)
        payload = _unwrap(data, "queryAsyncJobResult")
        status = int(payload.get("jobstatus", 0))
        if status == 1:
            result = payload.get("jobresult")
            return result if isinstance(result, dict) else {}
        if status == 2:
            raise ApiError(
                "async job %s 失败: code=%s result=%r"
                % (jobid, payload.get("jobresultcode"), payload.get("jobresult"))
            )
        time.sleep(interval)
    raise ApiError("async job %s 等待超时(%.0fs)" % (jobid, timeout))


def percentile(sorted_values: List[float], pct: float) -> Optional[float]:
    if not sorted_values:
        return None
    if len(sorted_values) == 1:
        return sorted_values[0]
    k = (len(sorted_values) - 1) * (pct / 100.0)
    lo = int(math.floor(k))
    hi = int(math.ceil(k))
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] * (hi - k) + sorted_values[hi] * (k - lo)


def summarize_latency(latencies_ms: List[float]) -> Dict[str, Optional[float]]:
    if not latencies_ms:
        return {
            "min": None,
            "mean": None,
            "p50": None,
            "p90": None,
            "p95": None,
            "p99": None,
            "max": None,
        }
    s = sorted(latencies_ms)
    return {
        "min": round(s[0], 3),
        "mean": round(sum(s) / len(s), 3),
        "p50": round(percentile(s, 50.0), 3),
        "p90": round(percentile(s, 90.0), 3),
        "p95": round(percentile(s, 95.0), 3),
        "p99": round(percentile(s, 99.0), 3),
        "max": round(s[-1], 3),
    }


class PhaseOutcome:
    def __init__(self) -> None:
        self.latencies_ms: List[float] = []
        self.errors: List[str] = []
        self.success_count = 0
        self.started_at = 0.0
        self.finished_at = 0.0

    @property
    def elapsed_seconds(self) -> float:
        return max(self.finished_at - self.started_at, 1e-9)


def run_phase(
    worker_fn: Callable[[], float],
    workers: int,
    duration_seconds: float,
    discard_results: bool,
) -> PhaseOutcome:
    """启动固定数量的 worker 线程，持续执行 worker_fn 直到 duration 结束。"""
    outcome = PhaseOutcome()
    lock = threading.Lock()
    stop = threading.Event()

    def _worker() -> None:
        while not stop.is_set():
            try:
                latency_ms = worker_fn()
                if not discard_results:
                    with lock:
                        outcome.latencies_ms.append(latency_ms)
                        outcome.success_count += 1
            except Exception as exc:  # noqa: BLE001 - 统计错误率而不是中断压测
                if discard_results:
                    time.sleep(0.05)
                else:
                    with lock:
                        if len(outcome.errors) < 200:
                            outcome.errors.append("%s: %s" % (type(exc).__name__, exc))

    outcome.started_at = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_worker) for _ in range(workers)]
        time.sleep(duration_seconds)
        stop.set()
        for future in futures:
            future.result()
    outcome.finished_at = time.perf_counter()
    return outcome


def build_scenario_result(
    status: str,
    outcome: Optional[PhaseOutcome],
    workers: int,
    duration_seconds: float,
    error: Optional[str] = None,
) -> Dict[str, Any]:
    result: Dict[str, Any] = {
        "status": status,
        "workers": workers,
        "duration_seconds": duration_seconds,
    }
    if error:
        result["error"] = error
    if outcome is None:
        result.update(
            {
                "total_requests": 0,
                "success_count": 0,
                "error_count": 0,
                "error_rate_pct": None,
                "throughput_rps": None,
                "latency_ms": summarize_latency([]),
            }
        )
        return result
    total = outcome.success_count + len(outcome.errors)
    error_rate = (len(outcome.errors) / total * 100.0) if total else None
    result.update(
        {
            "elapsed_seconds": round(outcome.elapsed_seconds, 3),
            "total_requests": total,
            "success_count": outcome.success_count,
            "error_count": len(outcome.errors),
            "error_rate_pct": round(error_rate, 3) if error_rate is not None else None,
            "throughput_rps": round(outcome.success_count / outcome.elapsed_seconds, 3),
            "latency_ms": summarize_latency(outcome.latencies_ms),
            "sample_errors": outcome.errors[:5],
        }
    )
    return result


def run_list_vms(
    client: CloudStackClient,
    workers: int,
    warmup_seconds: float,
    duration_seconds: float,
) -> Dict[str, Any]:
    def one_call() -> float:
        t0 = time.perf_counter()
        client.list_items("listVirtualMachines", "virtualmachine", pagesize=500, page=1)
        return (time.perf_counter() - t0) * 1000.0

    if warmup_seconds > 0:
        run_phase(one_call, workers, warmup_seconds, discard_results=True)
    outcome = run_phase(one_call, workers, duration_seconds, discard_results=False)
    return build_scenario_result("ok", outcome, workers, duration_seconds)


def run_deploy_vm(
    client: CloudStackClient,
    workers: int,
    warmup_seconds: float,
    duration_seconds: float,
    label: str,
) -> Dict[str, Any]:
    zoneid, serviceofferingid, templateid, networkid = discover_deploy_params(client)
    counter = itertools.count(1)
    counter_lock = threading.Lock()

    def next_name() -> str:
        with counter_lock:
            idx = next(counter)
        return "perf-%s-%d" % (label, idx)[:80]

    def one_deploy() -> float:
        name = next_name()
        t0 = time.perf_counter()
        data = client.call(
            "deployVirtualMachine",
            zoneid=zoneid,
            serviceofferingid=serviceofferingid,
            templateid=templateid,
            networkids=networkid,
            name=name,
            displayname=name,
        )
        payload = _unwrap(data, "deployVirtualMachine")
        jobid = payload.get("jobid")
        vm_id = payload.get("id")
        if jobid:
            job_result = wait_async_job(client, str(jobid))
            vm = job_result.get("virtualmachine")
            if isinstance(vm, dict) and vm.get("id"):
                vm_id = vm["id"]
        latency_ms = (time.perf_counter() - t0) * 1000.0

        # 清理不计入测量耗时；清理失败也不影响本次压测统计
        destroy_vm_quietly(client, vm_id)
        return latency_ms

    if warmup_seconds > 0:
        run_phase(one_deploy, workers, warmup_seconds, discard_results=True)
    outcome = run_phase(one_deploy, workers, duration_seconds, discard_results=False)
    return build_scenario_result("ok", outcome, workers, duration_seconds)


def run_cluster_create(
    client: CloudStackClient,
    workers: int,
    size: int,
    label: str,
    poll_interval: float = 0.5,
    job_timeout: float = 300.0,
) -> Dict[str, Any]:
    """批量创建 size 台 VM：并发提交 deployVirtualMachine，等待整批全部就绪。"""
    zoneid, serviceofferingid, templateid, networkid = discover_deploy_params(client)
    prefix = "perf-%s-c%d" % (label, size)
    lock = threading.Lock()
    latencies_ms: List[float] = []
    errors: List[str] = []
    # errors 仅保留前 200 条样本；错误总数必须单独计数，避免 error_count / error_rate 被截断低估
    error_total = 0
    accepted_times: List[float] = []

    def deploy_one(index: int) -> None:
        nonlocal error_total
        name = "%s-%d" % (prefix, index)
        t0 = time.perf_counter()
        try:
            data = client.call(
                "deployVirtualMachine",
                zoneid=zoneid,
                serviceofferingid=serviceofferingid,
                templateid=templateid,
                networkids=networkid,
                name=name,
                displayname=name,
            )
            accepted_at = time.perf_counter()
            payload = _unwrap(data, "deployVirtualMachine")
            jobid = payload.get("jobid")
            if jobid:
                wait_async_job(client, str(jobid), timeout=job_timeout, interval=poll_interval)
            total_ms = (time.perf_counter() - t0) * 1000.0
            with lock:
                accepted_times.append(accepted_at)
                latencies_ms.append(total_ms)
        except Exception as exc:  # noqa: BLE001 - 统计错误率而不是中断压测
            with lock:
                error_total += 1
                if len(errors) < 200:
                    errors.append("%s: %s" % (type(exc).__name__, exc))

    started = time.perf_counter()
    max_workers = max(1, min(workers, size))
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(deploy_one, i) for i in range(size)]
        for future in futures:
            future.result()
    finished = time.perf_counter()
    elapsed = max(finished - started, 1e-9)
    dispatch_seconds = (max(accepted_times) - started) if accepted_times else 0.0
    total = len(latencies_ms) + error_total
    error_rate = (error_total / total * 100.0) if total else None
    result: Dict[str, Any] = {
        "status": "ok",
        "workers": max_workers,
        "batch_size": size,
        "dispatch_seconds": round(dispatch_seconds, 3),
        "elapsed_seconds": round(elapsed, 3),
        "total_requests": total,
        "success_count": len(latencies_ms),
        "error_count": error_total,
        "error_rate_pct": round(error_rate, 3) if error_rate is not None else None,
        "throughput_rps": round(len(latencies_ms) / elapsed, 3),
        "latency_ms": summarize_latency(latencies_ms),
        "sample_errors": errors[:5],
    }
    return result


def destroy_vm_quietly(client: CloudStackClient, vm_id: Optional[str]) -> None:
    if not vm_id:
        return
    try:
        ddata = client.call("destroyVirtualMachine", id=vm_id, expunge="true")
        dpayload = _unwrap(ddata, "destroyVirtualMachine")
        djobid = dpayload.get("jobid")
        if djobid:
            wait_async_job(client, str(djobid), timeout=120.0)
    except Exception:  # noqa: BLE001
        pass


def discover_deploy_params(
    client: CloudStackClient,
) -> Tuple[str, str, str, str]:
    zones = client.list_items("listZones", "zone")
    if not zones:
        raise ApiError("listZones 为空：Simulator Zone 尚未部署成功")
    zone = zones[0]
    zoneid = zone.get("id")
    if not zoneid:
        raise ApiError("zone 缺少 id: %r" % (zone,))

    offerings = client.list_items("listServiceOfferings", "serviceoffering")
    if not offerings:
        raise ApiError("listServiceOfferings 为空")
    serviceofferingid = offerings[0].get("id")
    if not serviceofferingid:
        raise ApiError("service offering 缺少 id")

    templates = client.list_items(
        "listTemplates", "template", templatefilter="featured", zoneid=zoneid
    )
    if not templates:
        templates = client.list_items(
            "listTemplates", "template", templatefilter="all", zoneid=zoneid
        )
    ready = [t for t in templates if str(t.get("isready", "true")).lower() == "true"]
    if not ready:
        raise ApiError("没有可用模板（listTemplates 返回 %d 条）" % len(templates))
    templateid = ready[0].get("id")
    if not templateid:
        raise ApiError("template 缺少 id")

    # advdualzone 部署了两个 Zone；deployVirtualMachine 不指定 networkids 时若 Zone 内
    # 尚无 Isolated 网络，会由 CloudStack 自动创建，但并发首次部署可能同时创建多个并报
    # “More than 1 default Isolated networks are found”。这里先探测一次网络；
    # 若为空，则串行执行一次不带 networkids 的部署触发默认网络创建，随后显式使用该网络。
    networks = client.list_items("listNetworks", "network", zoneid=zoneid)
    if not networks:
        preflight_name = "perf-preflight-network-init"
        data = client.call(
            "deployVirtualMachine",
            zoneid=zoneid,
            serviceofferingid=serviceofferingid,
            templateid=templateid,
            name=preflight_name,
            displayname=preflight_name,
        )
        payload = _unwrap(data, "deployVirtualMachine")
        preflight_vm_id = payload.get("id")
        preflight_jobid = payload.get("jobid")
        if preflight_jobid:
            job_result = wait_async_job(client, str(preflight_jobid))
            preflight_vm = job_result.get("virtualmachine")
            if isinstance(preflight_vm, dict) and preflight_vm.get("id"):
                preflight_vm_id = preflight_vm["id"]
        destroy_vm_quietly(client, preflight_vm_id)
        networks = client.list_items("listNetworks", "network", zoneid=zoneid)
    isolated = [n for n in networks if str(n.get("type", "")).lower() == "isolated"]
    defaults = [
        n
        for n in isolated
        if str(n.get("isdefault", "")).lower() in ("true", "1")
    ]
    candidates = defaults or isolated or networks
    if not candidates:
        raise ApiError("Zone %s 下没有可用网络（预部署后 listNetworks 仍为空）" % zoneid)
    networkid = candidates[0].get("id")
    if not networkid:
        raise ApiError("network 缺少 id: %r" % (candidates[0],))

    return str(zoneid), str(serviceofferingid), str(templateid), str(networkid)


def parse_meta(items: Optional[Iterable[str]]) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    for item in items or []:
        if "=" in item:
            k, v = item.split("=", 1)
            meta[k] = v
        else:
            meta[item] = ""
    return meta


CAPACITY_SNAPSHOT_TYPES = [
    ("memory", 0),
    ("cpu", 1),
    ("storage", 2),
    ("storage_allocated", 3),
    ("public_ip", 4),
    ("private_ip", 5),
]


def _compact_capacity_item(item: Dict[str, Any]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for key in (
        "type",
        "name",
        "zoneid",
        "zonename",
        "podid",
        "podname",
        "clusterid",
        "clustername",
        "capacityused",
        "capacitytotal",
        "capacityallocated",
        "percentused",
    ):
        if key in item and item[key] is not None:
            out[key] = item[key]
    return out


def collect_capacity_snapshot(client: CloudStackClient) -> Dict[str, Any]:
    """采集 zone 容量快照（listCapacity），用于排查批量创建触顶的具体容量维度。"""
    snapshot: Dict[str, Any] = {}
    try:
        zones = client.list_items("listZones", "zone")
        zoneid = str(zones[0].get("id")) if zones else None
    except Exception as exc:  # noqa: BLE001 - 诊断失败不影响压测
        return {"error": "%s: %s" % (type(exc).__name__, exc)}
    for cap_name, cap_type in CAPACITY_SNAPSHOT_TYPES:
        try:
            params: Dict[str, Any] = {"type": cap_type}
            if zoneid:
                params["zoneid"] = zoneid
            items = client.list_items("listCapacity", "capacity", **params)
            snapshot[cap_name] = [_compact_capacity_item(it) for it in items]
        except Exception as exc:  # noqa: BLE001
            snapshot[cap_name] = {"error": "%s: %s" % (type(exc).__name__, exc)}
    return snapshot


def collect_resource_snapshot(client: CloudStackClient) -> Dict[str, Any]:
    """采集网络/主存储/宿主机关键字段，辅助定位批量创建失败原因。"""
    snapshot: Dict[str, Any] = {}
    pool_keys = (
        "name", "state", "type", "pooltype", "capacity", "used", "allocated",
        "disksizetotal", "disksizeused", "disksizeallocated", "overprovisionfactor",
        "path", "zoneid", "clusterid", "podid",
    )
    host_keys = (
        "name", "state", "resourcestate", "cpu", "speed", "memory", "clusterid",
        "zonename", "clustertype", "type",
    )
    network_keys = (
        "name", "type", "guesttype", "cidr", "gateway", "netmask", "state",
        "vlan", "zoneid", "broadcasturi", "isdefault", "specifyipranges",
    )
    for api_name, item_key, keys, out_key in (
        ("listStoragePools", "storagepool", pool_keys, "storage_pools"),
        ("listHosts", "host", host_keys, "hosts"),
        ("listNetworks", "network", network_keys, "networks"),
    ):
        try:
            items = client.list_items(api_name, item_key)
            compact = []
            for it in items:
                compact.append(
                    {k: it.get(k) for k in keys if k in it and isinstance(it.get(k), (str, int, float, bool))}
                )
            snapshot[out_key] = compact
        except Exception as exc:  # noqa: BLE001 - 诊断失败不影响压测
            snapshot[out_key] = {"error": "%s: %s" % (type(exc).__name__, exc)}
    return snapshot


def summarize_capacity_snapshot(snapshot: Dict[str, Any]) -> str:
    parts = []
    for cap_name, _ in CAPACITY_SNAPSHOT_TYPES:
        items = snapshot.get(cap_name)
        if not items:
            parts.append("%s=empty" % cap_name)
            continue
        if isinstance(items, dict):
            parts.append("%s=err(%s)" % (cap_name, str(items.get("error"))[:80]))
            continue
        rows = []
        for it in items:
            rows.append(
                "%s/%s used=%s total=%s pct=%s"
                % (
                    it.get("clusterid") or it.get("podid") or it.get("zoneid") or "-",
                    it.get("type"),
                    it.get("capacityused"),
                    it.get("capacitytotal"),
                    it.get("percentused"),
                )
            )
        parts.append("%s=[%s]" % (cap_name, "; ".join(rows[:6])))
    return " | ".join(parts)


def parse_cluster_sizes(raw: str) -> List[int]:
    sizes: List[int] = []
    for part in str(raw or "").replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        value = int(part)
        if value < 1:
            raise ValueError("cluster size 必须 >= 1: %r" % raw)
        if value not in sizes:
            sizes.append(value)
    return sizes


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="CloudStack Simulator API 并发压测")
    parser.add_argument(
        "--endpoint",
        default=os.environ.get("CS_API_ENDPOINT", "http://127.0.0.1:8080/client/api"),
    )
    parser.add_argument("--username", default=os.environ.get("CS_USERNAME", "admin"))
    parser.add_argument("--password", default=os.environ.get("CS_PASSWORD", "password"))
    parser.add_argument("--label", default="unknown", help="结果标签，例如 baseline / candidate")
    parser.add_argument(
        "--scenario", choices=["all", "list_vms", "deploy_vm", "cluster_create"], default="all"
    )
    parser.add_argument("--concurrency", type=int, default=16)
    parser.add_argument("--warmup-seconds", type=float, default=15.0)
    parser.add_argument("--duration-seconds", type=float, default=45.0)
    parser.add_argument("--request-timeout", type=float, default=120.0)
    parser.add_argument(
        "--cluster-sizes",
        default="200,1000",
        help="批量创建集群场景的 VM 台数列表（逗号分隔），生成 cluster_create_<N> 场景",
    )
    parser.add_argument(
        "--cluster-concurrency", type=int, default=128, help="批量创建集群场景的最大并发提交数"
    )
    parser.add_argument("--output", required=True, help="输出 JSON 文件路径")
    parser.add_argument(
        "--meta",
        action="append",
        help="附加元数据 KEY=VALUE，可重复传入，例如 --meta commit=abc123",
    )
    args = parser.parse_args(argv)

    if args.concurrency < 1:
        parser.error("--concurrency 必须 >= 1")
    if args.cluster_concurrency < 1:
        parser.error("--cluster-concurrency 必须 >= 1")
    if args.duration_seconds <= 0:
        parser.error("--duration-seconds 必须 > 0")
    try:
        cluster_sizes = parse_cluster_sizes(args.cluster_sizes)
    except ValueError as exc:
        parser.error("--cluster-sizes 非法: %s" % exc)
    if args.scenario == "cluster_create" and not cluster_sizes:
        parser.error("--scenario cluster_create 需要至少一个 --cluster-sizes")

    client = CloudStackClient(args.endpoint, timeout=args.request_timeout)
    report: Dict[str, Any] = {
        "schema_version": 1,
        "label": args.label,
        "generated_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
        "meta": {
            "label": args.label,
            "endpoint": args.endpoint,
            "concurrency": args.concurrency,
            "warmup_seconds": args.warmup_seconds,
            "duration_seconds": args.duration_seconds,
            "request_timeout": args.request_timeout,
            "cluster_sizes": cluster_sizes,
            "cluster_concurrency": args.cluster_concurrency,
            "connection_mode": "keep-alive",
        },
        "scenarios": {},
    }
    report["meta"].update(parse_meta(args.meta))

    exit_code = 0
    try:
        client.login(args.username, args.password)
        if args.scenario == "all":
            scenarios = ["list_vms", "deploy_vm"] + [
                "cluster_create_%d" % size for size in cluster_sizes
            ]
        elif args.scenario == "cluster_create":
            scenarios = ["cluster_create_%d" % size for size in cluster_sizes]
        else:
            scenarios = [args.scenario]
        for name in scenarios:
            print("[bench] 开始场景 %s ..." % name, flush=True)
            try:
                if name == "list_vms":
                    res = run_list_vms(
                        client, args.concurrency, args.warmup_seconds, args.duration_seconds
                    )
                elif name == "deploy_vm":
                    res = run_deploy_vm(
                        client,
                        args.concurrency,
                        args.warmup_seconds,
                        args.duration_seconds,
                        args.label,
                    )
                else:
                    size = int(name.rsplit("_", 1)[1])
                    res = run_cluster_create(
                        client, args.cluster_concurrency, size, args.label
                    )
                report["scenarios"][name] = res
                lat = res.get("latency_ms") or {}
                if name.startswith("cluster_create_"):
                    print(
                        "[bench] 场景 %s 完成: success=%s error=%s throughput=%s vms/s elapsed=%ss dispatch=%ss p95=%s ms"
                        % (
                            name,
                            res.get("success_count"),
                            res.get("error_count"),
                            res.get("throughput_rps"),
                            res.get("elapsed_seconds"),
                            res.get("dispatch_seconds"),
                            lat.get("p95"),
                        ),
                        flush=True,
                    )
                    snapshot = collect_capacity_snapshot(client)
                    resources = collect_resource_snapshot(client)
                    report.setdefault("diagnostics", {})[name] = {
                        "capacity": snapshot,
                        "resources": resources,
                    }
                    print(
                        "[bench] 场景 %s 容量快照: %s"
                        % (name, summarize_capacity_snapshot(snapshot)),
                        flush=True,
                    )
                else:
                    print(
                        "[bench] 场景 %s 完成: success=%s error=%s throughput=%s rps p95=%s ms"
                        % (
                            name,
                            res.get("success_count"),
                            res.get("error_count"),
                            res.get("throughput_rps"),
                            lat.get("p95"),
                        ),
                        flush=True,
                    )
            except Exception as exc:  # noqa: BLE001
                exit_code = 2
                report["scenarios"][name] = build_scenario_result(
                    "error",
                    None,
                    args.cluster_concurrency if name.startswith("cluster_create_") else args.concurrency,
                    args.duration_seconds,
                    error="%s: %s" % (type(exc).__name__, exc),
                )
                print("[bench] 场景 %s 失败: %s" % (name, exc), file=sys.stderr, flush=True)
    except Exception as exc:  # noqa: BLE001
        exit_code = 2
        report["fatal_error"] = "%s: %s" % (type(exc).__name__, exc)
        print("[bench] 致命错误: %s" % exc, file=sys.stderr, flush=True)
    finally:
        out_dir = os.path.dirname(os.path.abspath(args.output))
        if out_dir:
            os.makedirs(out_dir, exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
        print("[bench] 结果已写入 %s" % args.output, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())