# QA 品质看板移动端优化（v1.2.4 已上线）

## 范围
- 目标站点 erp.example.com；Page worker-quality-dashboard。
- 当前运行镜像只读核验为 erpnext-hrms:v16.54.0-wqd，非内存中旧的 -final 基线。
- 当前页面脚本 SHA256：79756cc1d2485ce63b5767834137d1eab400b4fa55bb3e24ccc3c2122204472c。
- 仅一份 Custom App 页面 JS 的 HTML/CSS 改动；不改 Python/API、数据、权限、Socket.IO 订阅、定时器或其他列表。

## 原因与修复
390px 预览下排名表实际宽 430px，容器仅 356px；父卡片 overflow:hidden 导致右侧不良率和单据数裁切。疵点名称 white-space:nowrap + ellipsis 强制省略。

≤767px 使用 CSS grid 重排同一个 table：每个 QC 块显示姓名、排名、不良率，以及检验/不良/单据三个带标签数字。疵点名称换行。日期有显式标签，控件 44px 高。

所有新增选择器均以 wqd-wrap 限定，没有 document/body 观察器，也不接管列表 DOM。

## 已完成测试（独立本地预览，非生产发布）
- 使用当前站点 API 的只读快照，未创建测试业务单据；原始快照保留在本地 scratch，未提交仓库。
- 测试前 RED：右侧排名数据裁切、名称省略、控件过小。
- 修改后 GREEN：320/360/390/430/768/1024/1280 宽度通过 DOM 几何断言。
- 长姓名/长英文疵点压力用例通过；该用例仅限浏览器内存，未写数据库。
- 空数据提示通过；日期 change 事件仍调用原 API、携带选择的日期。
- node --check 和 git diff --check 通过。
- 上述初版预览不等于完整 Frappe 验收。后续已在隔离 staging 的完整 Desk 验证 320/360/390/430/768/1024/1280 布局、日期/阶段/工场筛选、空态、长文字、导航返回及真实 Socket.IO after-commit 事件；Guest API 被拒绝，授权用户可读取。真实 iOS Safari 未实机测试。生产统计数据未变化。

## 复测
`tests/qa_mobile_assertions.js` 在浏览器里执行后调用 `auditQAMobile()`。
预览 harness 为 `tests/qa_mobile_preview.html`，需要同目录提供：实际页面 JS 命名 dashboard.js、项目自带 jQuery 命名 jquery.min.js、以及经授权读取的本地 data.json（结构 {data: API看板结果, options: API筛选项结果}）。不要提交真实快照或凭据，不要把预览端口公开。

## 上线门槛与结果
- 独立 staging 验证已通过；候选镜像、资源和证据见 `docs/CHG-20261113-QA-MOBILE.md`。
- 已通过既有受控入口完成发布前备份，数据库 gzip 及公共/私有附件 tar 可读；未对这份新归档做恢复演练。
- 用户已批准 CHG-20261113-QA-MOBILE：“批准，通过全部检查后立即上线”。独立审核发现的回滚环境漂移及镜像身份问题已修复并复核通过。Compose 镜像别名检查在服务重建前拦停过一次，修复和受限续执行路径复核后成功发布；11 项离线安全测试通过。
- 从现有 -wqd 镜像构建新的派生镜像，仅替换此文件；不得在运行中的生产容器手改。保留原镜像 tag/digest 与 assets.json，构建后检查资源映射完整。
- 不需要 migrate、不需要数据恢复。若发布涉及重建/重启应用服务，在审批中标明维护窗口与短暂请求中断风险。
- 线上读回页面 JS 标记并复测；清服务/浏览器 Page 缓存应纳入受控发布。
- 生产六个应用服务已运行 `erpnext-hrms:v16.54.0-wqd-mobile-v1.2.4`；线上七种屏宽几何测试、实际实时事件、筛选、返回页面、任务卡片及派单回归通过；API 结果和相关源码指纹与发布前相同。
- 若已有浏览器仍显示旧布局，使用 ERP 内置“Reload / 重新加载”（电脑 Ctrl+Shift+R）。只做普通刷新未必移除 `_page:worker-quality-dashboard` 缓存，本次已复现并通过内置动作验证。

## 回滚
由同一受控部署流程切回 `erpnext-hrms:v16.54.0-wqd-before-mobile` 及已记录的镜像 ID，以保留发布前运行时页面修改；不要仅按旧 -wqd tag 回退。没有数据/模式变更，因此不应还原数据库。回滚也需相应授权。
