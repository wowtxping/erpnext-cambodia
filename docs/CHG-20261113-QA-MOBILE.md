# CHG-20261113-QA-MOBILE — QA 看板响应式布局发布

## 审批与范围
- 目标：生产 `erp.example.com`，Compose 项目 `erpnext`。
- 用户已通过审批按钮选择：**批准，通过全部检查后立即上线**。若前置检查不通过则停止。
- 仅替换 Custom App 的 `worker_quality_dashboard.js` 页面；不改统计/API/权限/订阅/定时器/业务数据，不执行 migrate。
- 六个应用服务切换同一镜像：backend、frontend、websocket、queue-short、queue-long、scheduler。数据库、Redis、网络、端口及卷不重建。
- 发布阶段可能短暂中断 ERP 全站请求；不宣称零停机。

## 已完成（发布前）
- 布局源提交：`e0282cddd6e9152aa93ef5d1c95b0b55ed15c8e1`，已移植到最新主线 `3507c1a` 之上，未回退 v1.2.3 任务列表修复。
- 候选镜像：`erpnext-hrms:v16.54.0-wqd-mobile-v1.2.4`。
- 候选镜像 ID：`sha256:78969c26370400ccd5ae47f7fba496596623dd1a8d61c43ff6f77d45d0dc7e70`。
- 页面 SHA256：`640a87feca017ee1c1f7004b8cdc4751b0d7b0378f2b1d3e9fdec5a117f9e54b`。
- 离线验证：Frappe 16.55.2 / ERPNext 16.54.0 / HRMS 16.53.1；API、hooks、assets.json 与基镜像一致，61 项资源映射及文件全部存在。
- 完整隔离 staging（`erpstg` / `staging.localhost` / 127.0.0.1:8081）已运行候选镜像：320/360/390/430/768/1024/1280 宽度全部通过 DOM 几何检查。
- staging：日期、阶段、工场筛选请求参数正确；空态正确；320px 长姓名/长英文疵点压力用例通过（仅浏览器内存，未写数据库）。
- staging：Socket.IO connected=true；实际 after-commit 品质更新事件到达浏览器，触发看板 API；不是等 60 秒兜底。
- staging：打开质检单列表后返回看板可见，桌面保留表格。未宣称已在真实 iOS Safari 测试。
- 用既有受控备份入口 `/opt/backup/nightly-backup.sh` 完成发布前备份；最新 ERP 归档 `erpnext-20261113-133758.tar.gz`。数据库 gzip 及公共/私有附件 tar 可完整读取。本次未对新归档执行恢复演练。
- `tests/task_subject_plain_text.cjs`、`tests/native_dispatch.cjs` 及发布器离线安全测试通过。

## 历史运行时差异与回滚
- 现有生产镜像 ID：`sha256:e1c398fa213432b05f903e8e47b6d231ac69388635bfd4f8f0ada5198ba39aed`。
- 生产运行时页面 SHA256：`79756cc1d2485ce63b5767834137d1eab400b4fa55bb3e24ccc3c2122204472c`，与原镜像内页面并不相同（历史运行时修改）。本次未在运行中容器编辑文件。
- 为避免简单回到旧 tag 时丢失历史页面修改，已从只读导出的当前页面构建回滚镜像 `erpnext-hrms:v16.54.0-wqd-before-mobile`。
- 回滚镜像 ID：`sha256:9dd4c243e1ce1be219376f4b511595884464b3abbc6dcc1ee56a60bfc76f249d`。
- 旧 public/js 副本存在无行为差异的末尾换行差别；实际加载路径为模块下 Page 文件。本次仅替换模块 Page 文件，不改旧副本内容。
- 回滚只切镜像和清页面缓存，不还原数据库；旧 env 原样另存 600 文件，不提交 Git。

## 受控执行器与停止条件
- `scripts/deploy_qa_mobile.py`：只接受本次变更和站点，校验审批有效期、执行器/清单哈希、独立审核结论、staging 证据、新备份哈希、镜像 ID、当前 env 指纹、卷和回环端口；一次性审批、独占锁、失败关闭。
- 修改 env 只允许 CUSTOM_IMAGE/CUSTOM_TAG；Compose 展开后必须只有对应服务 image 变化。不得打印配置、凭据或未脱敏命令输出。
- 发布后检查六个服务镜像/状态、页面哈希、本地及公网登录表单、任务列表脚本不变；失败则进入已批准的镜像回滚路径。
- 命令行 Python `-O` 禁止运行执行器，以免关闭断言验证。
- 生产执行前仍需独立审核最终执行器内容并绑定审批文件；审核失败、哈希变化、环境漂移、备份或 staging 不通过均不得上线。

## 生产验收（已完成）
- 六个应用服务于 2026-11-13 13:57 UTC 重建后正常运行，镜像 ID 与已验证候选一致；frontend 仍仅绑定 127.0.0.1:8080。
- 线上 320/360/390/430/768/1024/1280px 全部通过几何断言；手机为分块排名、桌面仍是表格，疵点无截断。
- 发布前后的 API 聚合结果（排除生成时间）、API 源码及验货任务列表脚本 SHA256 相同。
- 实际生产 after-commit 事件到达浏览器并触发看板 API，socket.connected=true；非等待 60 秒轮询。筛选参数正确，返回看板仍正常。
- 任务卡片高度 88.5px，可正常显示；编号 formatter 保留纯文本，无原始 HTML；添加仍直接弹派单，质检列表无 qt-page 样式残留。
- 复现旧 Page 的浏览器缓存后，普通刷新仍可能显示旧版；ERP 内置 `Reload` / `frappe.ui.toolbar.clear_cache()` 可清理并加载新版。电脑快捷键 Ctrl+Shift+R 绑定该动作。不得声称普通刷新必定清缓存。
- 发布执行器最终独立审核通过：`3fceaa668dcf317b5bf129d9b3aa2875ab5a54c037f018297af23cfbbedcc156`；11 项离线安全测试通过。
- 第一次执行在服务重建前因 root Compose 镜像别名比较误报停止；自动回滚也在同一检查点停止，六个旧服务始终正常运行。补齐两处已知 alias 的 image-only 比较及严格受限续执行后，保留原消耗标记完成本次发布，未重新发放审批或删除审计记录。
- 新归档未做恢复演练，真实 iOS Safari 未实机测试；本次没有执行数据库恢复、migrate 或测试业务单据写入。
