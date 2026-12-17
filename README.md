# 电商ERP

一个自用的轻量电商进销存系统：**采购入库 → 库存 → 销售订单锁库 → 发货扣减 → 售后回补**，外加模拟平台订单的定时拉取。FastAPI + Vue3 + Element Plus + MySQL 8 + Redis 7 + Celery，一条 Docker 命令整体起，也可以开发模式跑在本机。

## 它解决什么问题

- **防超卖**：库存变更只经 `InventoryService` 的四个方法，用数据库条件更新（`WHERE qty_available >= :q`）保证并发下不超卖，每次变动写流水，可对账。
- **幂等下单**：手动建单必须带 `Idempotency-Key`，网络重试/重复点击只产生一张订单。
- **平台订单自动进系统**：Celery beat 每 60 秒拉一次平台新订单，自动建单并审核锁库；导入失败可人工重试，重试不会重复建单。
- **权限**：RBAC（管理员 / 仓管 / 客服三个预置角色），按钮级权限到权限码。

## 业务主链路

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

## 架构

```mermaid
flowchart TB
    subgraph 浏览器
        FE[Vue3 + Element Plus<br/>5173]
    end
    subgraph 后端单体 FastAPI 8000
        API[api 层<br/>参数校验] --> SVC[services 层<br/>业务与事务]
        SVC --> M[models 层]
        SVC --> INV[InventoryService<br/>库存唯一入口]
    end
    subgraph 数据
        MY[(MySQL 8<br/>业务数据)]
        RD[(Redis 7<br/>单号序号 / 看板缓存 / Celery broker)]
    end
    W[Celery worker + beat<br/>拉单 / 重试] --> MY
    W --> RD
    W --> MP[模拟平台接口<br/>X-Shop-Token]
    FE -->|/api 代理| API
    API --> MY
    API --> RD
```

## ER（主要表）

```mermaid
erDiagram
    spu ||--o{ sku : "含单品"
    sku ||--o{ inventory : "分仓库库存"
    warehouse ||--o{ inventory : ""
    inventory ||--o{ inventory_txn : "流水只增不改"
    supplier ||--o{ purchase_order : ""
    purchase_order ||--o{ purchase_order_item : "SKU快照"
    shop ||--o{ sales_order : ""
    sales_order ||--o{ sales_order_item : "SKU快照"
    sales_order ||--o{ return_order : "售后"
    user ||--o{ user_role : ""
    role ||--o{ role_permission : ""
```

## 技术选型与理由

| 选型 | 理由 |
|---|---|
| FastAPI + Pydantic v2 | 参数校验与文档（/docs）现成；异步栈适合个人规模的并发 |
| SQLAlchemy 2.0 async + aiomysql | Web 侧异步；Celery/Alembic 用同步引擎（任务里不适合 async） |
| 防超卖：条件更新，不用悲观锁 / Redis 预扣 | 单体 + MySQL 的规模下，把余额判断放进 UPDATE 的 WHERE 最简单可靠 |
| Celery + Redis | 定时拉单只需要 beat + 一个任务；重试与幂等消费模式完整 |
| PyJWT + bcrypt | 无状态令牌，access 30 分钟 / refresh 7 天 |
| 异步引擎用 NullPool | aiomysql 连接绑定事件循环；Web/Celery/测试多循环上下文下池化连接会跨循环复用出错，本项目规模下建连开销可忽略 |
| Vue3 + Element Plus + ECharts | 后台管理界面标准组合，中文生态 |

## 快速开始

前置：Docker（本机已验证 OrbStack）、Miniconda/Anaconda。

```bash
# 1) 建 conda 环境（需要网络；清华源不可用时用官方源）
make env

# 2) 激活环境（每次开新终端都要）
source /opt/anaconda3/etc/profile.d/conda.sh && conda activate erp

# 3) 装依赖 + 起数据库容器 + 迁移 + 基础种子
make setup

# 4) 灌演示数据（幂等，已存在自动跳过）
make seed-demo

# 5) 起后端（新终端窗口）
make dev

# 6) 起前端（新终端窗口）
cd frontend && npm install && npm run dev

# 浏览器打开 http://localhost:5173
# admin / admin123456（另有两个账号 warehouse01 / cs01 同密码，权限不同）
```

一键整体起（不跑前端 dev，用 Nginx 打包版）：

```bash
docker compose -f deploy/docker-compose.yml up -d --build
# 浏览器打开 http://localhost:8088
docker compose -f deploy/docker-compose.yml down   # 用完停掉
```

## 目录结构

```
电商ERP/
├── backend/
│   ├── app/
│   │   ├── api/v1/       # 路由：auth/users/roles/inventory/purchase/sales/returns/platform/dashboard…
│   │   ├── services/     # 业务与事务（InventoryService 是库存唯一入口）
│   │   ├── models/       # system / master / inventory / purchase / sales / after_sale / platform
│   │   ├── schemas/      # Pydantic 入参
│   │   ├── core/         # config / deps(JWT+权限) / 异常 / 统一响应 / request_id / redis
│   │   ├── tasks/        # Celery：beat 每 60 秒拉平台订单
│   │   ├── utils/        # 状态机 / 单号 / 时区（北京日）
│   │   └── db/           # 双引擎（async+sync）、种子数据
│   ├── alembic/          # 迁移 0001~0008
│   └── tests/            # 101 个测试：单元 / api / 并发（防超卖、幂等）
├── frontend/             # Vue3 + TS + Pinia + Element Plus
├── deploy/               # dev 与全栈 compose
├── scripts/              # 种子 / 冒烟 / 造单 / 备份
└── docs/                 # 设计与计划文档、待办
```

## 常用命令

| 命令 | 作用 |
|---|---|
| `make setup` | 装依赖、起数据库容器、迁移、基础种子 |
| `make dev` | 后端开发服务（8000，热重载） |
| `make worker` | Celery worker（内嵌 beat，每 60 秒拉单） |
| `make test` | 全量测试（自动重建 erp_test 库，迁移每次都被验证） |
| `make lint` | ruff 检查 + 格式校验 |
| `make smoke` | 主链路冒烟（对运行中的服务：采购→下单→发货→售后，校验每步库存数字） |
| `make seed-demo` | 演示数据（30 采购单 / 200 订单 / 10 退货单，幂等） |
| `make mock-orders N=5` | 给模拟平台造 5 张订单（配合 `make worker` 演示自动拉单） |
| `make down` | 停开发库容器（保留数据卷） |

## 日常运维

### 备份与恢复

```bash
make backup                                  # 备份到 backups/时间戳.sql.gz，保留最近 30 份
make restore FILE=backups/20261217-214828.sql.gz   # 恢复前要求输入 YES 确认
```

备份走 `mysqldump --single-transaction`（不锁表）。**恢复会整库覆盖，务必确认时间点。**

### 数据导入导出

- **商品批量导入**：`POST /api/v1/imports/products` 上传 xlsx，表头
  `spu_code, spu_name, category, sku_code, sku_name, spec, unit, cost_price, sale_price, safe_stock`。
  有效行全部落库，失败行在响应里逐行报错（带 Excel 行号）。
- **期初库存导入**：`POST /api/v1/imports/opening-stock`，表头 `sku_code, warehouse_code, qty`；
  走正常入库流水（`IMP-` 开头的单号），库存页流水可追溯。
- **导出**：`GET /api/v1/exports/orders.csv`（支持 status/shop_id 筛选）、
  `GET /api/v1/exports/inventory-txns.csv`（支持 sku_id/warehouse_id/biz_type/biz_no）；
  UTF-8 带 BOM，Excel 直接打开不乱码。

### 平台自动拉单

```bash
make worker        # 常驻；beat 每 60 秒触发一次拉单
make mock-orders N=5   # 造 5 张模拟平台订单，一分钟内自动建单并审核
```

库存不足的平台单会停在「待审核」，在**平台订单页**点「重试」即可（补货后）。
拉单是 at-least-once + 幂等消费：worker 崩了重跑不会重复建单，也不会丢单。

### 日志

- 后端日志是 JSON 格式，每条带 `request_id`（响应头 `X-Request-ID` 同值），出问题按 id 检索。
- 操作日志（谁改了什么）在页面「操作日志」里查，接口 `GET /api/v1/audit-logs`。
- Celery 日志跟 worker 进程走（`make worker` 的终端，或容器 `erp-demo-stack-worker-1` 的 logs）。

### 常见故障

| 现象 | 原因与处理 |
|---|---|
| `make env` 报 `UnavailableInvalidChannel: 403` | 清华镜像源当前全面 403。用计划里的官方源命令建环境（Makefile 已写好），不要改 `~/.condarc` |
| 端口 13306/16379 被占 | 本机另有长期运行的 `interview-mysql/interview-redis`（3306/6379），本项目容器是 `erp-demo-mysql-1/redis-1`，别动前者 |
| `make test`/`make dev` 提示先激活环境 | 所有跑 Python 的目标都校验 `CONDA_DEFAULT_ENV=erp`，新终端先 `conda activate erp` |
| pip 装包超时 | 终端代理没开；或改用阿里云源 `make setup PIP_INDEX=https://mirrors.aliyun.com/pypi/simple/` |
| Celery 收到 `Received unregistered task` | 任务模块没注册，`app/tasks/celery_app.py` 的 `imports` 必须包含 `app.tasks.platform_tasks` |
| 前端登录后一直 401 | 后端没起或 5173 的 /api 代理目标不对（vite.config.ts 代理到 127.0.0.1:8000） |
| Docker 拉镜像慢/失败 | OrbStack 已配 docker.m.daocloud.io、docker.1panel.live 两个加速器；都超时说明网络代理没开 |

## 测试与质量

```bash
make test    # 101 passed：含并发防超卖（50 并发恰好 10 成功）、幂等下单（同 key 并发 20 次一张单）、
             # 同单并发审核（只成功 1 次）、拉单中断重跑无半截数据
make lint    # ruff check + format 全绿
npm run build   # 前端 vue-tsc 类型检查 + 构建
```

## 设计文档

完整设计与实施计划在 `docs/superpowers/`：`specs/2026-11-28-erp-demo-design.md`（做什么、为什么）、
`plans/2026-11-28-erp-demo.md`（按什么顺序、怎么验收）。实施过程中的计划外缺口记录在 `docs/待办.md`。
