# 系统整体架构（ARCHITECTURE）

> 更新频率：**低**（仅在技术栈、容器拓扑、部署架构或核心扩展模式调整时更新）。
> 最后更新：2026-11-30（基于仓库版本 `1.3.0` / `dev`）。

---

## 1. 技术栈与基础运行环境

| 层级 | 组件与版本 | 说明 |
|---|---|---|
| **框架与核心** | `Frappe v16.63.1` / `ERPNext v16.62.0` / `HRMS v16.60.2` | 核心源码只读，严禁直接修改 |
| **数据库与缓存** | `MariaDB 11.8` / `Redis 8.6-alpine` | `redis-cache`（缓存）+ `redis-queue`（后台队列/Socket.IO） |
| **运行时服务** | `backend` (Gunicorn) + `frontend` (Nginx) + `websocket` + `queue-short` + `queue-long` + `scheduler` + `db` + `redis-cache` + `redis-queue` | 共 9 个长期运行容器（详见 [local/compose.yaml](local/compose.yaml)） |
| **时区与字体** | `Asia/Bangkok`（UTC+7）、`fonts-noto-cjk`、`fonts-khmeros` | 支撑中/英/柬三语与 `wkhtmltopdf` A4 打印 |

---

## 2. 三套环境隔离矩阵

| 环境 | 部署位置 | 站点 / 入口 | 职责与隔离策略 |
|---|---|---|---|
| **本地开发（Local）** | WSL2 `~/erp` + Docker Compose (`local/`) | `localhost` · `http://localhost:8080` | 日常开发与端到端验证；绑定挂载 4 个自研 App；`mute_emails: 1`、`scheduler` 关闭，禁止外发邮件 |
| **预演验证（Staging）** | `/opt/erpnext-staging`（按需启停） | `erpstg` · `http://127.0.0.1:8081` | 与生产同版本镜像与数据库恢复演练（遵循 [docs/AGENTS.md](docs/AGENTS.md)） |
| **生产环境（Prod）** | `/opt/erpnext` | `erp.example.com`（Cloudflare Tunnel `<tunnel>` → `127.0.0.1:8080`） | 唯一对外线上站点；所有变更属 L3 审批流程，严禁本地会话直接改动 |

---

## 3. 分层扩展架构图

```mermaid
flowchart TB
    Client["浏览器 / 手机端入口 (/desk · /login · PWA 快捷方式)"] --> Nginx["frontend (Nginx :8080)"]
    Nginx --> Backend["backend (Gunicorn · Frappe v16 / ERPNext v16)"]
    Nginx --> WS["websocket (Socket.IO :9000)"]

    subgraph ExtLayer["仓库受控扩展层 (严禁修改 Frappe/ERPNext Core)"]
        Apps["独立 Custom Apps: completion · knitwear_piece_rate · knitwear_qc · knitwear_shipping · accessories_management · yarn_management · worker_grievance · garment_measurement · transit_warehouse"]
        Fixtures["元数据快照: fixtures/customisations.json (Custom Field / Script / Print / QC Defect)"]
        SiteHooks["前端静态补丁: site/qc_start.js · site/pwa (kill switch)"]
        Domain["纯 Python 领域层与离线单测: domain/*.py + tests/"]
    end

    Backend --> ExtLayer
    Backend --> Redis["redis-cache / redis-queue"]
    Backend --> MariaDB["MariaDB 11.8 (业务表与元数据)"]
    Redis --> Workers["queue-short / queue-long / scheduler"]
```

### 核心设计原则
1. **领域逻辑与框架解耦**：关键业务规则（如 [completion/domain/workflow.py](apps/completion/completion/domain/workflow.py)、[knitwear_piece_rate/domain/pricing.py](apps/knitwear_piece_rate/knitwear_piece_rate/domain/pricing.py) 及 `knitwear_shipping` 账本服务）抽离为纯 Python 模块，可在无 Frappe / DB 环境下毫秒级跑完离线单测。
2. **元数据外置、可重复安装**：基础站点扩展通过 [fixtures/customisations.json](fixtures/customisations.json) + `scripts/import_customisations.py` 管理；独立 App 的角色、工作区、侧边栏、桌面图标和权限通过幂等 `install.py` 在 `after_install` / `after_migrate` 中重建。
3. **无品牌新模块隔离**：自 `completion` 起，所有新建 Custom App 采用纯业务命名，不耦合特定公司品牌或个人账号配置；公司专属工作区与账号权限统一归口到 `knitwear_piece_rate` 与 `scripts/db/`。
4. **匿名面与业务面隔离**：`worker_grievance` 的公开 `/grievance` 是独立 HTML 文档（不经网站 base template），Guest 只访问四个 POST 白名单接口；所有 Desk 数据访问仍走标准 DocType 权限，公开响应由 `domain/public.py` 字段白名单生成，内部调查字段不进入序列化路径。

---

## 4. 开发与发布生命周期

`需求确认 → 数据模型/模块复用检查 → dev 分支编写与纯 Python 单测 → 本地 Docker 挂载验证（clear-cache + 手机/桌面实测）→ 更新 CHANGELOG/文档 → 提交推送 origin/dev → L3 Staging 演练与人工审批上线`
