# 升级记录

## 2026-12-03 — 生产版本核对（v16.54.0 → v16.61.0）

- 核对时间：2026-12-03 01:1x UTC+7，由 Ping 从生产服务器读出。
- 当前版本：Frappe 16.61.0 / ERPNext 16.61.0 / HRMS 16.60.1（c1a2f8a）；Python 3.14.10；MariaDB 11.8.9；Docker 29.10.1；宿主 Ubuntu 26.04.1 LTS（内核 7.0.0-44）。
- 生产镜像：`sha256:9c7189a0…`，标签 `stack=v16.61.0/hrms16.60.1`，源码 3fdef5f（v1.3.18，8 个自定义 app）。
- 从 16.54.0 升到 16.61.0 的具体时间、备份和验收记录还没写进本仓库，待补。
- 跟进：`local/Dockerfile` 改为给新生产服务器用的 `frappe/erpnext:v16.62.0`（固定 digest，Frappe 16.63.1）+ `hrms v16.60.2`，见 CHANGELOG 1.3.46。GHCR 上的 `v1.3.18` 镜像仍是旧版本（16.54.0 / hrms 16.53.1），**不要部署**，否则会降级。

## CHG-20261108-02 — v16.37.0 → v16.54.0

- 时间：2026-11-08 06:05–06:15 UTC（13:05–13:15 UTC+7）
- 执行：镜像 tag 切换 + `bench migrate`（835 条 patch，约 2 分 52 秒）
- 结果：成功。ERPNext 16.54.0 / Frappe 16.55.2
- 升级前备份：`/var/backups/upgrade/20261108-060500/`（db 1.5M、files 6.4M、private 419K，已 gzip/tar 校验 + SHA256SUMS）
- 演练：`/opt/erpnext-staging/REHEARSAL.md`（同一镜像、同一备份，先跑通再上生产）
- 验收：登录 / 质检单列表 16 行、列宽 168-86-138-75-137 与升级前一致 / 打印视图 7 张照片全部加载 /
  开始验货弹窗搜到 PR26-0032 / 疵点排行 22 行 / 质量趋势 4 行 / 队列与调度正常 / 升级后 Error Log 0
- 回滚点：`.env` 里 `ERPNEXT_VERSION=v16.37.0` + `dc.sh up -d`；若已迁移需叠加恢复上述备份
- 已知：`bench list-apps` 仍显示旧版本号（缓存），以 `python -c "import frappe; print(frappe.__version__)"` 为准

## CHG-20261109-01 — 安装 Frappe HR（hrms 16.53.1）

- 时间：2026-11-08 17:50–18:40 UTC（00:50–01:40 UTC+7）
- 变更：自定义镜像 `erpnext-hrms:v16.54.0-final`（frappe 16.55.2 + erpnext 16.54.0 + hrms 16.53.1，Node 24 与已构建 hrms 资源），`bench install-app hrms`
- 备份：`/var/backups/upgrade/hrms-20261108-175254/`（db 1.6M / files 6.7M / private 419K，gzip+tar 校验，SHA256SUMS）
- 结果：成功。`list-apps` = frappe / erpnext / hrms；员工、考勤、请假、工资单、招聘、绩效等单据已建；HR Setup 工作区与 "Frappe HR" 桌面图标正常
- 验证：/assets/hrms/images/frappe-hr-logo.svg 200、hrms.bundle.js/css 200、/app/employee 可开、质检单 20 行列宽不变
- 已知：安装后 Error Log 有一条 "Failed to erase demo data"（ERPNext 清演示数据遗留，不影响运行）

### 构建注意

1. `bench build` 写在 `sites/` 下会被 **VOLUME 丢弃**（base 镜像把 sites 声明为卷），必须再 `cp -a sites/assets/. assets/`。
2. 派生镜像里 `assets/hrms` 必须是 **symlink** 指向 `apps/hrms/hrms/public`，否则 `/assets/hrms/images/*` 与 `dist/*` 404。
3. `CUSTOM_TAG` 换新镜像后要 `up -d` 重建全部应用容器（各容器自带一份 assets）。
4. 构建后校验 `assets.json` 里 hrms js/css 路径真实存在（本次 css 哈希不一致，已在最终镜像重写为实际文件名）。

### 回滚

- 镜像：`.env` 去掉 `CUSTOM_IMAGE`/`CUSTOM_TAG` → `dc.sh up -d`（回 frappe/erpnext:v16.54.0）
- 但 hrms 已写库，仅回退镜像会让站点引用缺失应用 → 需恢复上面的备份

## 2026-11-10 — CHG-20261110-01 工人品质实时看板 (knitwear_qc)

- 新增 Custom App `knitwear_qc`（hooks / api / realtime / install / Desk Page）。
- 镜像 `erpnext-hrms:v16.54.0-wqd`（FROM v16.54.0-final + app + pip -e）。
- `install-app knitwear_qc`（frappe 16.55.2 / erpnext 16.54.0 不变）。
- `common_site_config.json`: webserver_host=erp.example.com, webserver_port=8080。
- `docker-compose.override.yaml`: frontend 增加网络别名 erp.example.com（websocket 回调用）。
- 备份: /var/backups/change/20261110_wqd/（db 1.9M + files 11M + private 920K，gzip/tar 校验通过）。
- 验证: 页面 /app/worker-quality-dashboard 可开；Socket 已连接；发布事件后 3 秒内局部刷新；质检单列表无回归；Error Log 0。
- 回滚: .env 改回 CUSTOM_TAG=v16.54.0-final + 恢复 override/common_site_config 备份 + 重启；DB 用上述备份恢复。

### CHG-20261110-01 补充：质量工作区快捷入口

- 在标准工作区 `Quality` 增加快捷方式「工人品质看板 Worker Quality」（type=Page, link_to=worker-quality-dashboard）。
- 标准工作区不允许直接改 content，本次用 `frappe.flags.in_patch` 绕过校验写入（一次性）。
- **风险**：ERPNext 升级重新导入标准工作区时可能被覆盖；若消失，按同样两步重加：
  1. `Workspace Quality` 的 `shortcuts` 子表加一行；
  2. `content` 数组插入 `{"type":"shortcut","data":{"shortcut_name":"工人品质看板 Worker Quality","col":4}}`。
- 验证：质量主页显示 5 个快捷入口，点击进入看板，数据与 Socket 正常。

## 升级检查清单（每次升级照此执行）

### 0. 前置
- [ ] 确认 nightly-backup 最近一次成功（`/var/backups/nightly`，保留 7 份）
- [ ] 记录当前版本：`bench --site erp.example.com version`（frappe / erpnext / hrms）
- [ ] 在 GitHub 打好 release tag，确认仓库干净

### 1. Staging 演练（/opt/erpnext-staging）
- [ ] 用同一套 Dockerfile 链重建镜像
- [ ] `bench --site staging.localhost migrate`
- [ ] 回归：质检单平板录入、疵点弹窗（三语）、QC/主管签名、14 个车间报告、产前会记录与 PDF

### 2. 生产升级
- [ ] 维护模式：`bench --site erp.example.com set-maintenance-mode on`（确认返回 503）
- [ ] 更新 `.env` 的 ERPNEXT_VERSION
- [ ] `/opt/erpnext/dc.sh pull && /opt/erpnext/dc.sh up -d`
- [ ] `bench --site erp.example.com migrate`
- [ ] `bench --site erp.example.com clear-cache`；重启 scheduler / queue-*
- [ ] 关闭维护模式

### 3. 升级后必检（缺一不可）
- [ ] `/home/frappe/frappe-bench/assets/assets.json` 条目数 = **61**（少了会白屏）
- [ ] 桌面图标数量正常（14 个左右），无 404 资源
- [ ] 质量主页 6 个快捷按钮位置正确（开始验货 / 趋势 / 排行 / 质检单 / 会议记录 / QA品质看板）
- [ ] 标准 Quality 工作区快捷入口是否被官方覆盖 → 需要时重跑 `scripts/db/qc_reports_tiles.py`
- [ ] 14 个车间报告 DocType 与角色仍在（`QC %Report` 列表）
- [ ] 质检单列表列宽/隐藏列/手机端卡片样式正常
- [ ] 打印：`QC 验货报告（毛衫）`、`QC 产前会记录（毛衫）` 各出一份 PDF，图片与签名正常
- [ ] 看板：`/desk/qc-dashboards/worker-quality-dashboard` Socket 已连接，KPI 有数
- [ ] QC 权限：QC 账号只看到自己的质检单；主管看全部
- [ ] Error Log 无新增错误

### 4. 回滚
- [ ] 镜像回退：`docker tag erpnext-hrms:<上一版> erpnext-hrms:current && dc.sh up -d`
- [ ] 数据库回滚：恢复 `/var/backups/nightly` 最近一份（需停服务，属 L3，需批准）
