# AGENTS.md — ERPNext 项目开发与运维约束

> 本文件为仓库根目录的全局代理约束（Codex、Claude Code、Antigravity 等均会自动读取）。
> 默认交流语言：**简体中文**；代码、命令、DocType 与字段名保留英文。
> 生产与演练环境安全红线详见 [docs/AGENTS.md](docs/AGENTS.md)（L0–L4 授权矩阵具有最高优先级）。

---

## 0. 核心项目文档与更新频率

开始任何新功能或改动字段前，请先查阅下表对应文档，并在触发条件满足时同步维护：

| 文件 | 作用 | 更新频率 |
|---|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | 系统整体架构、容器拓扑与分层设计 | 低 |
| [MODULES.md](MODULES.md) | 已有模块与可复用组件索引（防止重复开发） | 新增功能时 |
| [DATA_MODEL.md](DATA_MODEL.md) | DocType、关键字段语义与冲突防护（防止数据结构冲突） | 字段变更时 |
| [CHANGELOG.md](CHANGELOG.md) | 追踪版本演进与上线发布记录 | 功能发布时 |

---

## 1. 环境定位与安全红线

| 环境 | 路径 / 地址 | 说明 |
|---|---|---|
| **本地开发仓库** | `~/erp`（WSL2，分支 `dev`） | 日常开发默认环境；勿放在 `/mnt/c/` |
| **本地测试站点** | `http://localhost:8080`（站点 `localhost`） | 容器 `knitwear-erp-local-backend-1`，账号见 `local/.env` |
| **生产 / 演练** | `erp.example.com`（`/opt/erpnext`）/ `erpstg` | **禁止未经明确批准直接变更**，严格遵循 [docs/AGENTS.md](docs/AGENTS.md) |

- **严禁触碰生产**：本地开发的修改与数据测试只作用于 `~/erp` 与 `localhost` 容器，不得连接或改写生产站点。
- **保密原则**：不得在代码、日志、提交说明或回复中明文泄露 `site_config.json`、`encryption_key`、数据库密码、Token 或客户/员工敏感资料。
- **保护用户未完成工作区**：不要擅自修改、清理或提交非当前任务相关的既有本地改动（如未提交的 `README.md`、`android/` 目录及本地测试草稿）。

---

## 2. Custom App 与架构约定

1. **新 Custom App 严格去品牌化**：
   - 后续所有新建 Custom App（例如 [apps/completion](apps/completion)），在应用名、模块名、包名、源码、注释、测试、Fixtures 与邮箱中**严禁出现 `knitwear` / `示例`**。
   - 每个新建模块需自带类似 `test_no_brand_name_leak` 的静态防泄漏测试。
2. **公司专属账号授权集中管理**：
   - 针对具体账号（如 `@example.com`）或工作区快捷入口的幂等脚本，不得硬编码进通用无品牌模块，统一放在 [apps/knitwear_piece_rate/knitwear_piece_rate/install.py](apps/knitwear_piece_rate/knitwear_piece_rate/install.py) 与 [scripts/db/](scripts/db)（如 [setup_completion_user_roles.py](scripts/db/setup_completion_user_roles.py)）。
3. **禁止改写核心代码**：
   - 严禁直接修改 `apps/frappe` 或 `apps/erpnext`。所有功能通过独立 Custom App、Hooks、DocType、Print Format 与 `fixtures/customisations.json` 实现。
   - 修改 `fixtures/customisations.json` 后必须做 `json.loads` 校验，并通过 `scripts/import_customisations.py` 导入本地站点后执行 `bench --site localhost clear-cache`。

---

## 3. Frappe v16 与本地栈避坑铁律

1. **文件换行符必须保持 LF（`\n`）**：
   - 在 Windows / PowerShell 下编辑 WSL 文件后，必须通过 Python 将 `\r\n` 规范化为 `\n`；**禁止**在 PowerShell 内使用未转义的 `sed -i s/\r$//`。
2. **Custom DocType 注入 JS**：
   - Frappe v16 会对 `custom == 1` 的 DocType（如 `Production Order`）跳过 `hooks.py` 的 `doctype_js`。此类页面扩展必须注册到 `app_include_js`；`hooks.py` 里的 `_stamp_assets()` 会自动给每个 `/assets/<app>/...` 地址加文件内容哈希（`h=`），文件一改地址就变；手动 `?v=N` 可保留但不再必需。新 App 有 `app_include_js` 时复制同一个 `_stamp_assets`（`tests/test_asset_stamp.py` 校验）。
3. **DocType 字段命名避冲突**：
   - 严禁使用 `process` 等会遮蔽 `frappe.model.meta.Meta` 方法名的字段名（示例：`Completion Order` 已改用 `route_process`）。
4. **User `role_profiles` 叠加授权规则**：
   - Frappe v16 的 `User.populate_role_profile_roles()` 会在保存时用 `role_profiles` 的并集**覆盖** `user.roles`：
     - 已有 `role_profiles` 的用户（如车间主管绑定了 `部门主管`），必须用 `user.append("role_profiles", ...)` 追加新角色配置组，严禁使用 `user.set("role_profiles", ...)` 清掉原有配置组。
     - 未绑定 `role_profiles` 的用户（如多角色管理员 `user1`、`user2`），应直接向 `user.roles` 追加角色，切勿误绑单个 `Role Profile` 导致原有权限被清空。
5. **桌面图标与侧边栏（Frappe v16）**：
   - `/desk` 首页 `Desktop Icon` 权限校验要求解析 `bootinfo.module_sidebars`：独立模块计算型侧边栏应使用 `icon_type="Link"`, `link_type="Workspace Sidebar"`, `link_to="<Module>"`（插改时传入 `ignore_links=True`）。
   - 向 `Manufacturing` 左侧菜单追加链接，统一通过 `Custom Sidebar`（`module="Manufacturing", user=""`）幂等维护；`Workspace` 与 `Custom Sidebar` 均需同步更新 `shortcuts` 与 `content` JSON 布局并刷新缓存。
6. **容器内 PDF 导出不走 HTTP 回环**：
   - 后端容器内调用 `wkhtmltopdf` 访问 `http://localhost:8080/assets/...` 会触发回环连接失败；自定义 A4 PDF 下载接口需将本地 `/files/...` 图片/签名转为 Base64 Data URI 内嵌后直接调用 `frappe.utils.pdf.get_pdf`。
7. **表单与列表交互一致性**：
   - 复用 4 行 20 格组别弹窗（单选，默认 `A`）与 4:3 画布签名弹窗（关闭弹窗时从 DOM 移除 `$wrapper`，防止重复 ID 冲突）。
   - **移动端角色工作区按钮卡片主页规范**：后续为各角色定制移动端工作区主页时，统一复用 [qc_inspector_home.js](apps/knitwear_qc/knitwear_qc/public/js/qc_inspector_home.js) 风格：
     - 顶部可选通栏渐变主操作卡片（`grid-column: 1 / -1`、半透明圆角图标框、实时徽标与右箭头 `→`），仅在存在明确高频主入口时使用；不设主入口时全部使用对称 2 列圆角白底标准卡片（`repeat(2, minmax(0, 1fr))`、`border-radius: 16px`、顶部 `3px` 彩色点缀条、`40×40` 浅色底 SVG 线性图标方框、按 `frappe.boot.lang` 自动切换中/英主副标题、轻阴影、按压缩放反馈与胶囊实时徽标）。
     - 仅在 `@media (max-width: 1366px)` 下覆盖工作区，桌面端（`>= 1367px`）隐藏卡片容器以完整保留原生工作区；`<= 991px` 时两组改为纵向堆叠，平板保持 QA组/生产组左右分栏。
     - 工作区判定必须优先检查 `frappe.get_route()`（如 `["Workspaces", "<Name>"]`），仅在路由为空时回退精确标准化路径（严禁使用 `/desk/<ws>/` 前缀匹配），并在路由切离工作区时立即清理 DOM 与 body 标记类，避免污染 `/desk/<ws>/<doctype>` 等子页面。
   - 移动端重点保障 `360px–390px` 窄屏显示：不出现横向溢出、关键对比数值与操作按钮保持单行清晰可读。
   - **移动端页面验收必看真实渲染**：`bench clear-cache` 后使用无头 Chromium（`390×844` / `360×740`）检查截图及 `scrollWidth <= clientWidth`，清理生成的临时验证数据与草稿。

---

## 4. 常用命令、测试与发布规范

### 本地服务与站点命令

```bash
# 查看状态 / 重启后端与队列（修改 Python 代码后）
./local/dc.sh restart backend queue-short queue-long scheduler

# 执行迁移、安装钩子与清缓存
docker exec knitwear-erp-local-backend-1 bench --site localhost migrate
docker exec knitwear-erp-local-backend-1 bench --site localhost execute completion.install.setup_completion
docker exec knitwear-erp-local-backend-1 bench --site localhost clear-cache
```

### 离线单元测试（提交前必跑）

```bash
cd ~/erp
python3 -m unittest discover -s apps/completion/tests -p test_*.py -v
python3 -m unittest discover -s apps/knitwear_piece_rate/tests -p test_*.py -v
python3 -m unittest discover -s apps/knitwear_qc/tests -p test_*.py -v
python3 -m unittest discover -s apps/knitwear_shipping/tests -p test_*.py -v
python3 -m unittest discover -s tests -p test_*.py -v   # test_wire_format 依赖 node
```

### Git 提交与推送规范

- **仅在用户明确要求时**执行 `git commit` 与 `git push`。
- 按变更需要递增 [VERSION](VERSION)，并在 [CHANGELOG.md](CHANGELOG.md) 顶部补充本版本变更记录；所有文档与交接状态严格依据已实测结果如实陈述。
- 使用 `git add <明确路径>` 逐项暂存，严禁 `git add -A` 误提交 `README.md`、`android/`、`local/backups/`、`local/.env` 或临时截图脚本。
- **Win11 + WSL2 推送提示**：若 WSL 内 `git push origin dev` 出现 TLS/HTTP 408 超时，可在 Windows PowerShell 使用系统 `git.exe` 走 `HTTP/1.1` 推送（仅针对当前仓库）：
  ```powershell
  git -c "safe.directory=*" -c http.version=HTTP/1.1 -c http.postBuffer=524288000 -C "\\wsl.localhost\Ubuntu\home\wowtxping\erp" push origin dev
  ```
