# CloudStack Simulator 源码 Fork 复现性能问题

> 对话记录存档，整理自 2026-12-20 的一次技术问答。

## 提问

核心工具：CloudStack Simulator，怎么 fork 源代码复现性能问题？

## 回答

> 核心要点：CloudStack Simulator（`cloudstack-simulator`）是**纯 Java 模拟环境，不需要真实 KVM/Xen/存储/网络硬件**，用 Mock 模拟 Host、VM、存储池、Agent，非常适合复现 API 慢、并发调度卡、DB 锁、Manager 层性能退化、事件队列阻塞这类性能缺陷；但它**没有真实硬件 IO/虚拟化开销**，如果你的性能问题是真实宿主机 IO、网卡、Libvirt 调用瓶颈，Simulator 只能复现上层管理逻辑，无法完全复现底层硬件瓶颈。

### 一、Fork 官方源码仓库

官方主仓库：`https://github.com/apache/cloudstack`

```bash
# 1. 浏览器上点 Fork，复制到你自己 github 账号
# 2. 克隆你 fork 后的仓库
git clone https://github.com/<你的用户名>/cloudstack.git
cd cloudstack
# 建议新建独立分支，专门做性能复现，不要直接在 main 上改
git checkout -b perf/reproduce-<issue-id>
```

> 版本选择：**尽量和线上出问题的 CloudStack 版本保持一致**（4.18 / 4.19 / 4.20 等），checkout 对应 release tag，版本不一致很可能性能问题已经被上游修复，复现失败。

```bash
git checkout release/4.19
```

### 二、编译环境准备

CloudStack 是 Maven 多模块项目，Simulator 是独立模块：`engine/simulator`

依赖：

- JDK 11 / JDK 17（对应版本要求，4.19 推荐 JDK 11）
- Maven 3.8+
- MySQL 8.0（Simulator 依然需要 CloudStack 主数据库，DB 是真实 MySQL，这一点很关键，很多 DB 锁性能问题是可以在 Simulator 复现的）

```bash
# 全量编译，跳过测试，先把基础包编译出来
mvn -P simulator -DskipTests clean install
```

> `-P simulator` 就是激活 simulator 相关 profile，编译出 simulator 组件。

### 三、初始化数据库 & 启动 Simulator

CloudStack Simulator 启动方式有两种，推荐 **All-In-One Simulator（simulator AIO）**：

1. 初始化 cloud 数据库，执行 db upgrade 脚本
2. 启动 management server，simulator 模式下，它会自动注册模拟 Host、模拟 Primary Storage、模拟 Secondary Storage，不需要真实 hypervisor agent

```bash
# 典型启动命令（不同版本脚本略有差异，源码里 engine/simulator 下有说明）
mvn -pl engine/simulator -P simulator jetty:run
# 或者使用项目自带的 setup/dev 脚本启动 simulator AIO
```

启动成功后，访问 CloudStack UI / API，你会看到大量模拟 Host，所有 VM 创建、迁移、快照操作都是模拟调用，不真正创建虚拟机。

### 四、复现性能问题的关键策略（最重要）

#### ✅ 第一步：明确性能问题的触发条件

复现前一定要把 issue 的复现条件写清楚：

- 是**并发 API 调用？** 比如批量 deployVM、批量 destroyVM
- 是**长时间运行内存泄漏 / GC 劣化？**
- 是**数据库行锁、事务长时间阻塞？**
- 是 **Dispatcher / EventBus / 任务队列堆积？**
- 是某个 Manager 类（VMManager、StorageManager、OrchestrationManager）循环、同步锁、N+1 DB 查询？

> ⚠️ Simulator 优势：**可以放大并发、批量任务，快速触发上层 Manager 调度、事务、队列瓶颈；缺点：没有真实 libvirt、qemu、存储 IO 耗时，底层硬件相关性能问题无法复现。**

#### ✅ 第二步：压测触发脚本

可以用：

1. CloudStack 官方 `cloudmonkey` CLI
2. 或者写 Python / Java 脚本，并发调用 CloudStack API，复现 issue 里的并发请求

```python
# 示例：并发批量 deployVirtualMachine，模拟线上压测
# 复现原 issue 描述：高并发部署 VM 时，Management Server 响应超时，数据库锁等待飙升
```

#### ✅ 第三步：性能采样与抓证据（复现性能问题核心）

复现的时候一定要采集性能证据，定位根因：

1. **JVM 侧**：jstat GC、jstack 线程 dump、async-profiler / JFR 火焰图
   - 抓线程阻塞、锁竞争、热点方法（大概率就是你要找的性能瓶颈代码）

   ```bash
   jstack <pid> > thread_dump_1.txt
   jcmd <pid> JFR.start duration=120s filename=perf.jfr
   ```

2. **MySQL 侧**：开启慢查询日志、`SHOW PROCESSLIST`、`innodb_lock_waits`，抓慢 SQL、锁等待、长事务
3. 对比基线：**官方原版 release 分支跑同样压测 vs 你的 fork 分支跑同样压测**，确认可以稳定复现退化。

#### ✅ 第四步：定位代码，在 fork 分支修改验证

拿到火焰图 / 线程栈之后，定位到对应的类，一般在：

- `server/src/main/java/org/apache/cloudstack/...Manager.java`
- `engine/orchestration`
- `engine/simulator` 里的 SimulatorAgent、SimulatorManager（如果你怀疑是模拟器本身代码 bug，就在这个模块改）

修改代码后重新编译，再次压测，对比指标，验证性能是否恢复。

### 五、提交 PR 到上游 Apache CloudStack

复现 + 修复完成之后：

```bash
git add .
git commit -s -m "Fix: <性能问题描述> (ISSUE #xxxx)"
git push origin perf/reproduce-<issue-id>
```

然后在你的 fork 仓库发起 Pull Request 到 apache/cloudstack 主仓库，PR 描述里附上：

- 原始 issue 链接
- 复现步骤（Simulator 压测方法）
- 性能对比数据（压测 QPS、延迟、GC、慢 SQL 对比）
- 火焰图 / 线程 dump 证据

### 六、常见踩坑

1. **版本错配**：线上是 4.18，你拿 main 分支复现，很多 bug 已经修复，复现不出来，一定要锁定 release tag
2. **误以为 Simulator 可以复现真实硬件性能**：如果原问题是真实 KVM 宿主机 qemu IO 慢、libvirt 调用超时，Simulator 模拟的调用是瞬时返回，**这种问题 Simulator 复现不了，必须用真实 KVM AIO 环境**
3. **数据库没有调优**：Simulator 依然依赖 MySQL，MySQL 默认配置很弱，压测的时候容易误判成 CloudStack 代码性能问题，建议 MySQL 参数和线上保持一致
4. **Maven 编译失败**：CloudStack 依赖很多外部包，国内环境建议配置 maven 镜像，JDK 版本严格匹配该 release 要求

如果需要，可以进一步补齐：

- 一份针对**指定 CloudStack 版本**的 Simulator 一键启动脚本
- 并发 deployVM 压测 Python 脚本
- JFR 火焰图采集脚本

前提是先确认要复现的版本，以及具体的性能 issue（比如批量 VM 部署慢 / 迁移卡顿 / API 超时）。
