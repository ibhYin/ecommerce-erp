# 电商 ERP Demo 设计文档

> 日期：2026-11-28　状态：已与用户对齐　配套计划：`docs/superpowers/plans/2026-11-28-erp-demo.md`
> 读者：实施模型的工程师（或 AI 代理）。本文回答「做什么、为什么、哪些已经定了」；怎么做、按什么顺序做见配套计划。

## 1. 意图与背景

用户将在 **3～7 天后**参加 **Python 后端**面试，需要从零搭一个**电商 ERP demo**，用途有三个：

1. 面试时能现场演示；
2. 能作为项目写进简历；
3. 面试官追问时，用户本人能讲清每一处设计。

第三点决定了本项目的取舍：**代码由实施模型写，但必须让用户看得懂、讲得出**。所以范围要克制，每个模块都要有一个能对应到面试题的「讲解点」，不为堆技术而加东西。

项目目录 `/Volumes/xiaoPai/电商ERP`，当前为空。

## 2. 成功标准与反目标

**到面试那天算成功的样子**

- 能在 5 分钟内按演示脚本完整走一遍主链路，不翻车。
- 三个亮点各有一段能现场跑的测试作证据：库存防超卖、幂等下单、异步拉单。
- 用户不看稿能讲完演示，并回答文档里随机抽的 20 道题。
- README 里架构图、ER 图、流程图齐全，别人照着 README 能一键跑起来。

**反目标（做到这些等于失败）**

- 演示时报错、数据对不上。
- 用户讲不清自己项目里的代码（代码是 AI 写的，但面试的是用户）。
- 简历或文档里出现没有实测过的性能数字。
- 堆了用不上的中间件（微服务、Kafka、K8s 等），一问就露馅。

## 3. 目标、非目标

### 3.1 目标

1. **一条完整的主链路**：采购 → 入库 → 库存 → 销售订单（锁库）→ 发货（扣减）→ 售后退货（回补）。
2. **三个扛追问的亮点**
   - 库存防超卖：数据库条件更新 + 并发测试；
   - 单据状态机 + 幂等下单；
   - Celery 定时拉取平台订单（模拟平台）。
3. **前端核心页面**能现场点（Vue3 + Element Plus）。
4. **面试材料**：README（架构图、ER 图）、面试问答、5 分钟演示脚本、简历写法。

### 3.2 非目标（明确不做）

微服务、K8s、消息队列中间件（Kafka/RabbitMQ）、真实电商平台对接、支付、SSO/OAuth、多租户、MRP/BOM/生产工单、总账凭证、国际化、移动端、动态菜单表、独立的发货单实体。

## 4. 约束

### 4.1 用户定下的部分（不得更改）

| 事项 | 决定 |
|---|---|
| 岗位方向 | Python 后端 |
| 后端框架 | FastAPI |
| 前端 | Vue3 + Element Plus 核心页面 |
| Python 环境 | 用 conda 建 |
| 时间 | 3～7 天 |
| 交接方式 | 计划由本会话产出，实施由用户切换其他模型完成；**逐阶段实施**，不一次性做完 |

### 4.2 环境事实（2026-11-28 实测）

**机器**

- Intel Core i5-8259U（4 核 8 线程），**整机内存 8G**，macOS 15.8.2，x86_64。
- 项目盘 `/Volumes/xiaoPai`：外接 USB 盘，APFS，以 `noowners` 挂载，剩 907G。系统盘剩 72G。
- conda 环境默认建在 `/opt/anaconda3/envs`（系统盘）。

**conda**

- Anaconda3 在 `/opt/anaconda3`，conda 24.7.1，libmamba solver。
- **非交互 shell 里 conda 不可直接用**（函数存在但 `CONDA_EXE` 为空，报 `permission denied`）。每条命令必须以 `source /opt/anaconda3/etc/profile.d/conda.sh &&` 开头。
- **用户的 `~/.condarc` 指向清华镜像，而清华镜像目前对任何客户端都返回 403**（直连和走代理都一样）。实测默认配置下 `conda create` 直接失败：`UnavailableInvalidChannel: HTTP 403 FORBIDDEN`。
- **已验证可用的建环境命令**（dry-run 通过，解析出 Python 3.12.11）：
  `conda create -n erp python=3.12 -y --override-channels -c https://repo.anaconda.com/pkgs/main`
- 已存在环境：`base`(3.11.7)、`ai-engineering`(3.11.11)、`colmap`(3.10.18)、`interview`(3.13.5)、`langchain`(3.10.18)。**一律不动**，本项目新建专用环境 `erp`。

**网络**

- 终端里设了代理：`ALL_PROXY`、`HTTP_PROXY`、`HTTPS_PROXY` = `http://127.0.0.1:7897`，`NO_PROXY=localhost,127.0.0.1,::1`。代理软件没开时，走代理的请求会全部失败。
- 宿主机（走代理）实测：`pypi.org` 正常且快；`registry.npmjs.org` 正常；`repo.anaconda.com` 正常；`conda.anaconda.org` 正常；`github.com` 正常；`npmmirror.com` 正常；**清华源全部 403**。
- 直连（不走代理）实测：阿里云 PyPI、腾讯云 PyPI、npmmirror 正常且快；`pypi.org` 很慢（12 秒超时）；`repo.anaconda.com` 正常。
- Docker Hub 加速镜像（OrbStack 已配 3 个）：`docker.m.daocloud.io`、`docker.1panel.live` 可达；`dockerhub.icu` 超时。

**Docker**

- 引擎是 OrbStack 29.8.2，x86_64，虚拟机 8 CPU、约 3.9G 内存，运行中。数据目录在 `/Volumes/xiaoPai/OrbStackData`（盘掉线则 Docker 整体不可用）。
- **本机没有安装 MySQL / Redis，数据库一律跑容器。**
- 本机已有镜像：`mysql:8.4`、`redis:7-alpine`、`nginx:latest`、`alpine:latest`。开发库直接用前两个，**不需要拉镜像**。
- **正在运行、与本项目无关、绝对不能动的容器**：`interview-mysql`（mysql:8.4，占 `127.0.0.1:3306`）、`interview-redis`（redis:7-alpine，占 `127.0.0.1:6379`）、`dockerlab-nginx`。
- 因此 **3306 和 6379 已被占用**，本项目使用 **13306（MySQL）和 16379（Redis）**。已确认空闲的端口：80、8000、5173、8088、13306、16379。

**其他工具**

- 系统 `python3` 是 Homebrew 3.15.2 —— **不要用**。无 uv、pyenv、poetry。
- Node：非交互 shell 是 brew 的 v24.1.0（npm 11.3.0）；交互 shell 默认是 nvm 的 v24.20.0。没有 pnpm、yarn。npm 指向官方源。
- git：Apple Command Line Tools 自带。编辑器：VS Code。
- 风险：项目路径含中文（`电商ERP`），个别构建工具可能不兼容。所有命令里路径必须加引号；若某个工具因中文路径报错，把项目移到纯英文路径后继续，并在 `docs/待办.md` 记一笔。

### 4.3 出计划一方做的决定（用户已批准，实施时照此）

这些是设计决策，不是用户逐条确认过的。若实施中有充分理由要改，先向用户说明再改。

| 事项 | 决定 | 理由 |
|---|---|---|
| Python 版本 | 3.12 | 预编译包覆盖最稳 |
| Web 数据访问 | SQLAlchemy 2.0 async + aiomysql | FastAPI 主流用法，面试可聊 |
| Celery / Alembic 数据访问 | 同步引擎 + PyMySQL | 任务和迁移里不适合用 async |
| ORM 驱动 | aiomysql、PyMySQL，并显式安装 `cryptography` | MySQL 8 默认认证插件 `caching_sha2_password` 在非 TLS 连接下需要它 |
| 密码哈希 | `bcrypt` 库直接调用 | passlib 已停止维护且与新版 bcrypt 不兼容 |
| 防超卖 | 条件更新，不用悲观锁、不用 Redis 预扣 | Demo 规模用不上；讲清「为什么不用」更加分 |
| 发货 | 在销售订单上直接操作，不建发货单 | 少一个实体，主链路更清楚 |
| 平台对接 | 内置模拟平台（HTTP 接口 + 店铺令牌） | 不接真实平台，但保留「拉单、幂等、确认」的真实结构 |
| 菜单 | 前端静态路由，不做动态菜单表 | 省时间，权限仍由权限码控制 |
| 时间存储 | 统一 UTC | 习惯问题，避免时区混乱 |
| 容器内 Python | `python:3.12-slim` + pip | conda 只管本机开发环境 |
| MySQL 镜像 | `mysql:8.4`（本机已有） | 省一次拉镜像；功能上与 8.0 无差别 |
| 前端包管理 | npm | 本机没有 pnpm |
| 计划与设计文档位置 | `docs/superpowers/` | 与用户已安装的技能约定一致 |

## 5. 业务主链路

```mermaid
flowchart LR
    A[采购单<br/>draft→approved] -->|收货入库 increase| B[(库存<br/>available / locked)]
    B -->|销售订单审核 lock| C[销售订单<br/>pending→audited]
    C -->|发货 unlock_and_deduct| D[shipped→completed]
    C -->|取消 release| E[cancelled]
    D -->|售后申请| F[退货单<br/>applied→approved]
    F -->|收货 increase| B
    G[模拟平台订单] -->|Celery 每 60 秒拉取| C
```

一句话版：**采购入库增加可用库存；销售订单审核时把可用库存锁成锁定库存；发货时扣掉锁定库存；取消时把锁定库存放回可用库存；售后收货再把库存加回可用库存。** 每一次变动都写一条库存流水。

## 6. 核心设计

### 6.1 库存模型

**两张表**

- `inventory`：`(sku_id, warehouse_id)` 唯一，记录 `qty_available`（可用）和 `qty_locked`（锁定）。两列都有 `>= 0` 的 CHECK 约束。
- `inventory_txn`（流水）：只增不改。每次变动记一条：`biz_type`、`biz_no`、`qty_available_change`、`qty_locked_change`（有符号）、`qty_available_after`、`qty_locked_after`。变动后余额必须在**同一事务内更新后回读**，不能在 Python 里自己算。

**唯一入口**：`app/services/inventory_service.py` 的 `InventoryService`。其他任何模块禁止直接 UPDATE `inventory`。

| 方法 | qty_available | qty_locked | 谁调用 | biz_type |
|---|---|---|---|---|
| `increase` | +q | 不变 | 采购收货、售后收货 | `purchase_receipt` / `return_in` |
| `lock` | −q | +q | 销售订单审核 | `sales_lock` |
| `release` | +q | −q | 销售订单取消 | `sales_release` |
| `unlock_and_deduct` | 不变 | −q | 销售订单发货 | `sales_deduct` |

签名统一：

```python
class InventoryService:
    @classmethod
    def increase(cls, session, sku_id, warehouse_id, qty, biz_type, biz_no) -> InventoryTxn: ...
    @classmethod
    def lock(cls, session, sku_id, warehouse_id, qty, biz_type, biz_no) -> InventoryTxn: ...
    @classmethod
    def release(cls, session, sku_id, warehouse_id, qty, biz_type, biz_no) -> InventoryTxn: ...
    @classmethod
    def unlock_and_deduct(cls, session, sku_id, warehouse_id, qty, biz_type, biz_no) -> InventoryTxn: ...
```

其余三个方法与 `lock` 同名同参。

**规则**

- **防超卖靠条件更新**。以 `lock` 为例：

  ```sql
  UPDATE inventory
     SET qty_available = qty_available - :q,
         qty_locked   = qty_locked   + :q
   WHERE sku_id = :s AND warehouse_id = :w
     AND qty_available >= :q;
  ```

  影响行数为 0 → 抛 `InsufficientStockError` → 接口返回 409。**不允许「先 SELECT 出数量，在 Python 里判断够不够，再 UPDATE」**，那是典型的先检查后执行竞态。
- `release` 和 `unlock_and_deduct` 的条件是 `qty_locked >= :q`；不满足说明数据不一致，抛 `InvalidStockOperationError`（409）并记错误日志。
- `increase` 在库存行不存在时自动建行。
- `qty` 必须是正整数；由 Pydantic 层拦截（0、负数、超大值一律 422），服务层再断言一次。
- 一张单据涉及多个 SKU 时，按 `(sku_id, warehouse_id)` **升序**逐个执行，避免交叉加锁造成死锁。
- 不变量：流水累计 = 余额；`qty_available >= 0`；`qty_locked >= 0`。
- 低库存：`sku.safe_stock` 为安全库存，`qty_available < safe_stock` 即为低库存。

### 6.2 单据状态机

状态用字符串枚举，存在 `app/models/enums.py`。流转表集中在 `app/utils/state_machine.py`：

```python
def assert_transition(doc_type: str, current: str, target: str) -> None   # 非法流转抛 InvalidTransitionError
def can_transition(doc_type: str, current: str, target: str) -> bool
```

**流转必须用带当前状态条件的 UPDATE 完成**，不能先读状态再改：

```sql
UPDATE sales_order SET status = 'audited', audited_at = :now
 WHERE id = :id AND status = 'pending';
```

影响行数为 0 → `InvalidTransitionError` → 409，整个事务回滚（库存不会被动）。这样两个请求同时审核同一张订单时，只有一个能成功。

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> submitted
    submitted --> approved
    approved --> partially_received
    approved --> completed
    partially_received --> partially_received: 继续分批收货
    partially_received --> completed
    draft --> cancelled
    submitted --> cancelled
    approved --> cancelled
```

**采购单 `purchase_order`**：`draft → submitted → approved → partially_received → completed`；`draft / submitted / approved → cancelled`（已有收货后不可取消）。可分批收货，每次收货生成一张 `purchase_receipt` 并调用 `increase`；一次收齐则直接到 `completed`。

```mermaid
stateDiagram-v2
    [*] --> pending
    pending --> audited: 审核，lock
    audited --> shipped: 发货，unlock_and_deduct
    shipped --> completed
    pending --> cancelled: 无库存操作
    audited --> cancelled: release
```

**销售订单 `sales_order`**：`pending → audited → shipped → completed`；`pending / audited → cancelled`。审核调用 `lock`，发货调用 `unlock_and_deduct`，`audited` 状态下取消调用 `release`。发货直接在订单上操作，记录 `logistics_company` 和 `tracking_no`。

```mermaid
stateDiagram-v2
    [*] --> applied
    applied --> approved
    applied --> rejected
    approved --> received: 收货，increase
    approved --> rejected
    received --> refunded
    refunded --> closed
```

**退货单 `return_order`**：`applied → approved → received → refunded → closed`；`applied / approved → rejected`。`received` 时调用 `increase`；`refunded` 只改状态。退货数量不能超过「订单行数量 − 该行未驳回的退货数量之和」。

单据和流水**不做软删除**，状态只向前流转。

### 6.3 幂等与单号

**手动创建销售订单必须带请求头 `Idempotency-Key`**

- 缺失 → 400。`request_hash = sha256(method + path + body)`。
- 表 `idempotency_record(key 唯一, user_id, request_hash, status_code, response_body)`，与订单**在同一事务内**写入。所以记录存在就意味着那次请求成功提交过。
- 服务层签名（`app/services/sales_order_service.py`）：

```python
@dataclass
class SalesOrderCreateResult:
    order: SalesOrder
    replayed: bool

async def create_sales_order(session, user_id, payload, idempotency_key: str | None) -> SalesOrderCreateResult: ...
```

- 流程：先 INSERT 幂等记录 → 建单 → 把响应写回记录 → 提交。INSERT 撞唯一索引（`IntegrityError`）→ 回滚 → 读出已有记录：`request_hash` 相同则原样重放（同状态码、同响应体），不同则抛 `IdempotencyConflictError`（409）。
- 并发同 key：后来的请求会阻塞在唯一索引上，等第一个事务提交后收到重复键错误，然后走重放。**结果恰好是一张订单**。
- 平台订单不走幂等键，靠 `sales_order.platform_order_no` 唯一索引兜底。

**单号**

- 格式：`前缀 + yyyyMMdd + 6 位序号`，如 `SO20261128000001`。前缀：`PO` 采购单、`PR` 入库单、`SO` 销售订单、`RT` 退货单。日期按 Asia/Shanghai。
- 序号：Redis `INCR`，key 为 `erp:seq:{前缀}:{yyyyMMdd}`，过期 48 小时。Redis 不可用时退化为 6 位随机数并在撞唯一索引时重试一次。
- 位置：`app/utils/order_no.py`，提供 async 和 sync 两个入口（Celery worker 里用 sync 版）：

```python
async def next_order_no(prefix: str) -> str: ...
def next_order_no_sync(prefix: str) -> str: ...
```

### 6.4 平台订单接入

这是项目「电商」味道的来源，也是异步任务的讲解点。

**模拟平台**（本项目内置，代表外部电商平台；用 `X-Shop-Token` 请求头校验店铺令牌，不走 JWT）

- `POST /mock/platform/orders/generate`：造测试单（需 JWT，权限 `platform_order:generate`）。
- `GET /mock/platform/orders`：返回该店铺所有 `new` 状态的订单，**不改状态**。
- `POST /mock/platform/orders/ack`：收到确认后把指定订单标记为 `delivered`。

模拟平台的订单存在 `mock_platform_order` 表，`payload` 是 JSON。

**拉单任务**（`app/tasks/platform_tasks.py`，Celery beat 每 60 秒触发 `pull_platform_orders`）

1. 对每个启用的店铺：`GET /mock/platform/orders`。
2. 对每一张平台订单开**一个独立事务**：写 `platform_order_raw` → 幂等创建销售订单（`source = platform`）→ 尝试自动审核（锁库）。库存不足时订单留在 `pending`，原因写入原始记录的 `error_msg`。创建完全失败（如 SKU 不存在）则原始记录标为 `failed`。
3. 整批处理完后，对处理过的订单（成功或失败）调用 `ack`。没确认的订单下次还会被拉到；中途出异常则本轮不确认，重跑时靠幂等去重。

这套结构是 **at-least-once 投递 + 幂等消费**：任务中途挂掉不会丢单，也不会重复建单。

**代码分三层**（都在 `app/services/platform_sync_service.py`，全部是同步函数）：HTTP 层 `fetch_new_orders(shop)` 与 `ack_orders(shop, platform_order_nos)`；数据库层 `process_platform_orders(shop_id, orders) -> PullResult`；编排层 `run_pull_platform_orders() -> dict[str, PullResult]`。完整签名：

```python
@dataclass
class PullResult:
    pulled: int = 0
    imported: int = 0      # 新建销售订单数
    deduped: int = 0       # 已存在被跳过数
    pending: int = 0       # 库存不足停留 pending 数
    failed: int = 0        # 业务失败（raw=failed）数
    errors: list[str] = field(default_factory=list)

def fetch_new_orders(shop: Shop) -> list[dict]: ...
def ack_orders(shop: Shop, platform_order_nos: list[str]) -> None: ...
def process_platform_orders(shop_id: int, orders: list[dict]) -> PullResult: ...
def run_pull_platform_orders() -> dict[str, PullResult]: ...
```

分层的目的是测试时可以替换 HTTP 层、直接测数据库层，不需要启动 worker。

- Celery 任务：`bind=True, max_retries=3, retry_backoff=True`。任务函数拆成可独立测试的普通函数 `run_pull_platform_orders()` 和一层很薄的 Celery 封装。
- worker 走同步引擎；访问模拟平台用 httpx 同步客户端，基址由 `MOCK_PLATFORM_BASE_URL` 配置。

### 6.5 认证与权限

- 登录成功签发 access token（30 分钟）和 refresh token（7 天），JWT（PyJWT）。**JWT 的 `sub` 声明必须是字符串**（新版 PyJWT 对整数 `sub` 直接报错）。
- 密码用 `bcrypt` 库哈希。轮数由配置项 `BCRYPT_ROUNDS` 控制，默认 12；测试环境用 4（每个测试都会重新灌种子，默认轮数会拖慢测试）。
- 两个依赖：`get_current_user`、`require_permission("sales_order:audit")`。
- RBAC 五张表：`user`、`role`、`permission`、`user_role`、`role_permission`。权限码格式 `资源:动作`，**唯一来源是代码里的枚举** `app/core/permissions.py`，种子脚本把它同步进 `permission` 表。
- 前端路由静态；按钮按权限码显隐。
- `audit_log`：所有写操作成功后记一条（谁、何时、哪个动作、哪张单据、request_id、状态码）。用独立 session 提交，不随业务事务回滚。

**预置角色与权限**

| 角色 code | 名称 | 权限 |
|---|---|---|
| `admin` | 管理员 | 全部 |
| `warehouse` | 仓管 | dashboard:read；inventory:read；spu:read；sku:read；warehouse 全部；supplier 全部；purchase_order 全部；sales_order:read；sales_order:ship；return_order:read；return_order:receive；shop:read |
| `cs` | 客服 | dashboard:read；inventory:read；spu:read；sku:read；sales_order:read / create / audit / cancel；return_order 全部；shop:read；platform_order:read |

预置账号：`admin`、`warehouse01`、`cs01`，密码都取自环境变量 `SEED_ADMIN_PASSWORD`（默认 `admin123456`）。

### 6.6 通用约定

- 接口前缀 `/api/v1`。
- 统一响应 `{code, message, data}`：成功 `code = 0`；**出错时 `code` 等于 HTTP 状态码**，细节放 `message` 和 `data`。
- HTTP 状态：201 创建成功；400 缺少幂等键；401 未登录；403 无权限；404 不存在；409 业务冲突（状态流转非法、库存不足、幂等冲突、数量超限）；422 参数错误。
- 分页：入参 `page`（从 1 开始）、`page_size`（默认 20，最大 100）；返回 `{items, total, page, page_size}`。
- 金额一律 `Decimal` + 数据库 `DECIMAL(18,4)`，禁止 float。**接口里金额以字符串传输**，前端不参与金额计算（合计由后端给）。
- 时间统一 UTC 存取。用自定义类型 `UTCDateTime`：写入前转 UTC，读出后补 `timezone.utc`（MySQL 的 DATETIME 不保留时区）。「今日」「单号日期」按 Asia/Shanghai 计算，工具函数放 `app/utils/time_utils.py`：

```python
def shanghai_today_range(now_utc: datetime) -> tuple[datetime, datetime]: ...
```

（返回北京时间「今日」对应的 UTC 起止区间。）
- 所有表带 `id / created_at / updated_at / created_by`。
- 关联关系统一 `lazy="selectin"`（async 下不能隐式懒加载）。
- 分层：`api` 只做参数校验和调用；业务逻辑和事务全在 `services`；`services` 不 import FastAPI 的 `Request`。
- 每个请求带 `X-Request-ID`（没有则生成），写进每条日志和响应头。
- 统一响应用 `app/core/response.py` 的 `ApiResponse[T]` 和 `ok(data)`。

## 7. 数据模型

通用：InnoDB、utf8mb4；主键 `id BIGINT` 自增。下列只列业务列。

**system**

| 表 | 列 | 约束 |
|---|---|---|
| `user` | username, password_hash, real_name, phone, is_active, last_login_at | username 唯一 |
| `role` | code, name, description | code 唯一 |
| `permission` | code, name, module | code 唯一 |
| `user_role` | user_id, role_id | (user_id, role_id) 唯一 |
| `role_permission` | role_id, permission_id | (role_id, permission_id) 唯一 |
| `audit_log` | user_id, username, action, resource_type, resource_id, request_id, method, path, status_code, client_ip, duration_ms, created_at | 只增不改 |
| `idempotency_record` | key, user_id, request_hash, status_code, response_body | key 唯一 |

**master**

| 表 | 列 | 约束 |
|---|---|---|
| `spu` | spu_code, name, category, brand, status | spu_code 唯一 |
| `sku` | spu_id, sku_code, name, spec, unit, cost_price, sale_price, safe_stock, status | sku_code 唯一；价格、safe_stock 均 `>= 0` |
| `warehouse` | code, name, address, is_active | code 唯一 |
| `supplier` | code, name, contact, phone | code 唯一 |
| `shop` | code, name, platform, platform_shop_token, is_active | code 唯一；token 唯一 |

**inventory**

| 表 | 列 | 约束 |
|---|---|---|
| `inventory` | sku_id, warehouse_id, qty_available, qty_locked | (sku_id, warehouse_id) 唯一；两列均 `>= 0` |
| `inventory_txn` | sku_id, warehouse_id, inventory_id, biz_type, biz_no, qty_available_change, qty_locked_change, qty_available_after, qty_locked_after, created_at, created_by | 只增不改；索引 (sku_id, warehouse_id, created_at)、(biz_type, biz_no) |

**purchase**

| 表 | 列 | 约束 |
|---|---|---|
| `purchase_order` | po_no, supplier_id, warehouse_id, status, total_amount, remark, submitted_at, approved_at, completed_at | po_no 唯一；索引 (supplier_id, status)、(status, created_at) |
| `purchase_order_item` | purchase_order_id, sku_id, sku_code, sku_name, qty, received_qty, price | (purchase_order_id, sku_id) 唯一；qty `> 0`；`0 <= received_qty <= qty` |
| `purchase_receipt` | pr_no, purchase_order_id, warehouse_id, remark | pr_no 唯一 |
| `purchase_receipt_item` | purchase_receipt_id, purchase_order_item_id, sku_id, qty, price | qty `> 0` |

**sales**

| 表 | 列 | 约束 |
|---|---|---|
| `sales_order` | so_no, shop_id, warehouse_id, status, source, platform_order_no, receiver_name, receiver_phone, receiver_address, remark, total_amount, total_qty, audited_at, shipped_at, completed_at, cancelled_at, logistics_company, tracking_no | so_no 唯一；platform_order_no 唯一（可空）；索引 (shop_id, status)、(status, created_at) |
| `sales_order_item` | sales_order_id, sku_id, sku_code, sku_name, qty, price, returned_qty | (sales_order_id, sku_id) 唯一；qty `> 0` |

**after_sale**

| 表 | 列 | 约束 |
|---|---|---|
| `return_order` | rt_no, sales_order_id, shop_id, warehouse_id, status, reason, refund_amount, total_qty, approved_at, received_at, refunded_at, closed_at, rejected_at, remark | rt_no 唯一；索引 (sales_order_id)、(status, created_at) |
| `return_order_item` | return_order_id, sales_order_item_id, sku_id, qty, price | (return_order_id, sales_order_item_id) 唯一 |

**platform**

| 表 | 列 | 约束 |
|---|---|---|
| `mock_platform_order` | shop_id, platform_order_no, payload(JSON), status(`new`/`delivered`) | platform_order_no 唯一；索引 (shop_id, status) |
| `platform_order_raw` | shop_id, platform_order_no, payload(JSON), status(`imported`/`failed`), sales_order_id, error_msg, pulled_at, imported_at | (shop_id, platform_order_no) 唯一；索引 (status) |

**快照列的含义**：单据行里的 `sku_code`、`sku_name`、`price` 是下单时的快照，之后商品改价改名不影响历史单据。

## 8. 接口清单

除 `/auth/login`、`/auth/refresh`、`/health` 和模拟平台接口外，全部需要 JWT。权限码未写明的增改查按资源名推导（如 `sku:read`、`sku:create`、`sku:update`）。

| 模块 | 方法与路径 | 权限码 | 说明 |
|---|---|---|---|
| 健康 | `GET /health` | 无 | 检查 DB 与 Redis |
| 认证 | `POST /auth/login` | 无 | 返回 access_token、refresh_token、用户信息、权限码列表 |
| 认证 | `POST /auth/refresh` | 无 | 用 refresh_token 换新令牌 |
| 认证 | `POST /auth/logout` | 登录即可 | 成功即可（无状态 JWT，不维护黑名单） |
| 认证 | `GET /auth/me` | 登录即可 | 当前用户与权限码 |
| 用户 | `GET /users`、`POST /users`、`GET /users/{id}`、`PUT /users/{id}`、`PUT /users/{id}/roles`、`PUT /users/{id}/password` | `user:read` / `user:create` / `user:update` | |
| 角色 | `GET /roles`、`POST /roles`、`GET /roles/{id}`、`PUT /roles/{id}`、`PUT /roles/{id}/permissions` | `role:read` / `role:create` / `role:update` | |
| 权限 | `GET /permissions` | `role:read` | 供角色分配界面使用 |
| 日志 | `GET /audit-logs` | `audit_log:read` | 支持按用户、动作、时间筛选 |
| 主数据 | `/spus`、`/skus`、`/warehouses`、`/suppliers`、`/shops` 各提供 列表、新增、详情、修改 | 资源名 + `:read` / `:create` / `:update` | 列表支持关键字与状态筛选 |
| 库存 | `GET /inventory` | `inventory:read` | 可按 sku_code、sku_name、warehouse_id、`low_stock=1` 筛选 |
| 库存 | `GET /inventory/txns` | `inventory:read` | 流水，可按 sku_id、warehouse_id、biz_type、biz_no 筛选 |
| 采购 | `POST /purchase-orders` | `purchase_order:create` | items：sku_id、qty、price（缺省取 cost_price） |
| 采购 | `GET /purchase-orders`、`GET /purchase-orders/{id}` | `purchase_order:read` | |
| 采购 | `POST /purchase-orders/{id}/submit`、`/approve`、`/cancel` | `purchase_order:submit` / `approve` / `cancel` | |
| 采购 | `POST /purchase-orders/{id}/receipts` | `purchase_order:receive` | items：purchase_order_item_id、qty |
| 销售 | `POST /sales-orders` | `sales_order:create` | 必须带 `Idempotency-Key`；items：sku_id、qty、price（缺省取 sale_price） |
| 销售 | `GET /sales-orders`、`GET /sales-orders/{id}` | `sales_order:read` | 可按 so_no、状态、shop_id、时间筛选 |
| 销售 | `POST /sales-orders/{id}/audit`、`/ship`、`/complete`、`/cancel` | `sales_order:audit` / `ship` / `complete` / `cancel` | ship 传 logistics_company、tracking_no；cancel 传 reason |
| 售后 | `POST /return-orders` | `return_order:create` | sales_order_id、reason、items：sales_order_item_id、qty |
| 售后 | `GET /return-orders`、`GET /return-orders/{id}` | `return_order:read` | |
| 售后 | `POST /return-orders/{id}/approve`、`/receive`、`/refund`、`/reject` | `return_order:approve` / `receive` / `refund` / `reject` | reject 传 reason |
| 平台 | `POST /mock/platform/orders/generate` | `platform_order:generate` | 入参 shop_id、count，可选 sku_codes（不传则从在售 SKU 随机） |
| 平台 | `GET /mock/platform/orders`、`POST /mock/platform/orders/ack` | 店铺令牌 | 模拟平台侧接口，不走 JWT 校验 |
| 平台 | `GET /platform-orders` | `platform_order:read` | 原始单列表，可按 status、shop_id 筛选 |
| 平台 | `POST /platform-orders/{id}/retry` | `platform_order:retry` | 人工重试：重新导入或重新审核 |
| 看板 | `GET /dashboard/summary` | `dashboard:read` | today_order_count、today_sales_amount、pending_ship_count、low_stock_count |
| 看板 | `GET /dashboard/trend?days=7` | `dashboard:read` | 每日订单数与销售额 |

**看板口径**：「今日」按 Asia/Shanghai 自然日；`today_order_count` 为今日创建、未取消的销售订单数；`today_sales_amount` 为其中已审核及之后状态的金额合计；`pending_ship_count` 为 `audited` 状态的订单数；`low_stock_count` 为低库存的 SKU 数。趋势按 `created_at` 统计未取消订单。

## 9. 前端

**技术**：Vue 3 + Vite + TypeScript + Element Plus + Pinia + Vue Router + Axios + ECharts（直接用 `echarts` 包），npm 管理。用 `npm create vue@latest` 生成（选 TypeScript、Router、Pinia）。

**约定**

- 开发服务跑 5173，`/api` 代理到 `http://localhost:8000`。
- axios 实例带拦截器：自动加 `Authorization`；拆统一响应（`code != 0` 时弹错误提示并 reject）；401 时跳登录。
- access token 与用户信息（含权限码）存 Pinia + localStorage。
- 路由守卫：未登录跳 `/login`。自定义指令 `v-permission` 按权限码隐藏按钮。
- `npm run build` 必须通过（含 `vue-tsc` 类型检查）。
- 界面文案中文。金额字符串直接展示，不在前端做加减。

**页面**

| 路由 | 页面 | 主要内容 |
|---|---|---|
| `/login` | 登录 | 用户名、密码 |
| `/` | 工作台 | 4 张统计卡片、近 7 天趋势折线图、低库存列表 |
| `/products` | 商品管理 | SPU 列表与编辑；SKU 编辑弹窗 |
| `/inventory` | 库存查询 | 列表与筛选；点行查看流水抽屉 |
| `/purchase-orders` | 采购单 | 列表、新建、详情抽屉、提交、审批、取消、收货弹窗 |
| `/sales-orders` | 销售订单 | 列表、新建、详情抽屉、审核、发货、完成、取消 |
| `/return-orders` | 售后单 | 列表、新建、详情、审核、收货、退款、驳回 |
| `/platform-orders` | 平台订单 | 原始单列表、状态与失败原因、重试、生成模拟单 |
| `/system/users`、`/system/roles` | 用户、角色 | 增改查、分配角色、分配权限 |
| `/system/audit-logs` | 操作日志 | 列表与筛选 |

## 10. 运行与部署

**Makefile 目标**（名字固定，行为如下）

| 目标 | 行为 |
|---|---|
| `make env` | 创建 conda 环境 `erp`（不需要先激活） |
| `make setup` | 在 `erp` 环境里安装依赖、启动开发库容器、迁移、灌基础种子 |
| `make dev` | 启动后端（uvicorn，8000 端口，热重载） |
| `make worker` | 启动 Celery worker（内嵌 beat） |
| `make test` | 跑全量测试 |
| `make lint` | ruff 检查与格式校验 |
| `make migrate` | `alembic upgrade head` |
| `make seed` | 基础种子：账号、角色、权限，以及仓库、供应商、店铺各 1 个（前端没有这三类主数据的页面，靠种子提供） |
| `make seed-demo` | 演示数据 |
| `make mock-orders N=5` | 给模拟平台造 N 张订单 |
| `make smoke` | 对运行中的服务跑主链路冒烟脚本 |
| `make down` | 停掉本项目的开发库容器 |

除 `make env` 外，所有会执行 Python 的目标先校验 `CONDA_DEFAULT_ENV=erp`，不满足就打印提示并退出，绝不落到系统 Python 上。

**环境变量**（`.env.example` 提交，`.env` 不提交）

`APP_ENV`、`DB_HOST`、`DB_PORT`、`DB_USER`、`DB_PASSWORD`、`DB_NAME`、`DB_TEST_NAME`、`REDIS_URL`、`REDIS_TEST_URL`、`JWT_SECRET`、`JWT_ACCESS_EXPIRE_MINUTES`、`JWT_REFRESH_EXPIRE_DAYS`、`CORS_ORIGINS`、`MOCK_PLATFORM_BASE_URL`、`SEED_ADMIN_PASSWORD`。

- `JWT_SECRET` 不得硬编码。开发环境缺失时启动随机生成并打警告；非开发环境缺失则启动失败。
- 测试使用独立库 `erp_test` 和 Redis 15 号库，绝不连开发库。测试库的表结构由 Alembic 迁移建出（不用 `create_all`）；每个测试开始前清空全部表并重新执行基础种子。
- 种子函数是 async 的（内部走异步引擎和 service 层），脚本入口用 `asyncio.run()` 调用：

```python
async def seed_base(session) -> None: ...
async def seed_demo(session) -> None: ...
```

**容器编排**（compose 项目名固定为 `erp-demo`，容器只绑定 `127.0.0.1`）

- `deploy/docker-compose.dev.yml`：`mysql`（`mysql:8.4`，宿主机 `13306` → 容器 `3306`，字符集 utf8mb4，命名卷 `erp_mysql_data`）、`redis`（`redis:7-alpine`，宿主机 `16379` → 容器 `6379`）。
- `deploy/docker-compose.yml`（全栈）：上述两个 + `migrate`（一次性执行迁移和基础种子）、`api`（等 `migrate` 成功后启动）、`worker`（Celery worker + beat）、`frontend`（Nginx，宿主机 `8088`）。
- 容器内访问 pip 用阿里云源（`https://mirrors.aliyun.com/pypi/simple/`），npm 用 npmmirror。容器拿不到宿主机终端的代理。
- **内存只有 8G**：开发时只起 `mysql`、`redis` 两个容器；全栈 compose 只在验收和演示时起，用完停掉。

**演示数据**（`make seed-demo`，固定随机种子保证每次一致）

3 个店铺、2 个仓库、3 个供应商、20 个 SKU、30 张采购单（大部分已完成）、最近 30 天的 200 张销售订单（约 60% 已完成、20% 已发货、10% 待发货、5% 待审核、5% 已取消）、约 10 张退货单。数据通过 service 层生成，保证库存与流水自洽；`created_at` 在脚本里回写以铺开 30 天。

## 11. 审查重点

下面五种情况最容易在演示时伤到用户。每一条都必须有对应的测试（见配套计划）。

1. 两个请求同时审核同一张销售订单 → 只有一个成功，库存只锁一份。
2. 数量为 0、负数或超大值 → 422，且不产生任何库存变动和单据变动。
3. 重复发货、取消已发货的订单、收货数量超过采购数量、退货数量超过可退数量 → 409，库存不变。
4. 任何人都能调模拟平台接口往 ERP 灌单 → 模拟平台接口必须校验店铺令牌。
5. 拉单任务中途失败留下半截数据 → 重试可重入；不存在「有原始记录却没有对应订单」的中间态（标为 `failed` 的除外）。

## 12. 面试材料要求

| 文件 | 内容 |
|---|---|
| `README.md` | 项目简介、业务流程图、架构图、ER 图、技术选型与理由、快速开始、目录结构 |
| `docs/面试问答.md` | 约 40 题，分组：项目介绍、架构选型、库存、订单、并发与幂等、异步任务、数据库与索引、权限、部署、工程实践。每题含「参考回答 + 常见追问链 + 对应代码位置（文件:函数）」 |
| `docs/演示脚本.md` | 5 分钟流程，逐步写清点哪里、说什么、库存数字应是多少；附翻车备用方案 |
| `docs/简历写法.md` | 项目描述 4～5 条；数字必须是实测值 |

原则：回答必须与代码实际实现一致，由实施模型对着代码写；拿不准的地方标注「请用户确认」，不要编。

## 13. 留给实施模型决定的部分

以下内容本设计不规定，实施模型按最佳实践自行决定，但要保持一致：

- 函数体实现、SQLAlchemy 查询写法、Alembic 迁移脚本的拆分粒度。
- 前端组件拆分、样式与布局细节。
- 具体的测试辅助函数与 mock 方式（但测试名和断言以配套计划为准）。
- 每个阶段内部的任务拆分粒度与 commit 次数（但要遵守「先写失败测试再实现」）。

超出上述范围、需要新增依赖、新增页面或改变本文已定设计时，**先停下来问用户**。
