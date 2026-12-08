# EXAMPLE ERP 二次开发仓库

一家针织厂 的 ERPNext 定制集合：自定义 app、数据库对象导出、镜像构建文件与运维脚本。

**当前版本：1.0.0**（见 `VERSION`）

## 目录

```
apps/knitwear_qc/     自定义 app：QA 品质看板、实时事件、统计 API
fixtures/            生产库导出的数据库对象快照（自定义字段/脚本/打印格式/报表/工作区/角色/权限）
build/               镜像构建文件（Dockerfile 链 + assets.json）
site/                站点级文件（qc_start.js）
scripts/             导出脚本与数据库变更脚本
docs/                生产安全规范、升级检查清单、部署说明
```

## 环境事实

| 项目 | 值 |
|---|---|
| 站点 | erp.example.com |
| Frappe / ERPNext / HRMS | 16.61.0 / 16.61.0 / 16.60.1（c1a2f8a） |
| 镜像 | 生产当前 `sha256:9c7189a0…`（标签 stack=v16.61.0/hrms16.60.1，源码 3fdef5f）；以后用 GHCR `ghcr.io/wowtxping/erp:v<VERSION>`，见 docs/DOCKER_IMAGE.md |
| Compose 项目 | erpnext，目录 /opt/erpnext |
| 运维入口 | /opt/erpnext/dc.sh |
| 自定义 app | frappe / erpnext / hrms + knitwear_qc、knitwear_shipping、knitwear_piece_rate、completion、accessories_management、yarn_management、worker_grievance、garment_measurement |

## 版本与发布约定

- 每次改动后：更新 `VERSION`（语义化：主.次.修订），在 `CHANGELOG.md` 顶部加一条（日期 / 版本 / 改了什么 / 影响范围 / 回滚方式）
- 提交信息：`<type>: <summary>`（feat / fix / chore / docs / db）
- 打 tag：`v1.0.0`，与 VERSION 保持一致
- 出问题回滚：`git checkout v<上一版>` 恢复文件，再按 `docs/UPGRADES.md` 的回滚章节处理数据库/镜像

## 恢复步骤（新机器或灾难恢复）

1. `git clone <repo> /opt/erpnext/custom-repo`
2. 用 `build/` 里的 Dockerfile 链重建镜像（注意 `assets.json` 必须 61 条）
3. `dc.sh up -d`，`bench --site erp.example.com migrate`
4. 导入 `fixtures/customisations.json`：`scripts/import_customisations.py`
5. 部署 `site/qc_start.js` 到 `sites/erp.example.com/public/files/`，确认 site_config 的 `app_include_js` 指向它
6. 按 `docs/UPGRADES.md` 第 3 节做验收

## 不要做的事

- 不修改 `apps/frappe`、`apps/erpnext` 源码（已核对：4585 个 .py 与官方镜像 0 差异）
- 不把密钥、API key、密码写进本仓库
- 不在生产容器里 `bench get-app`；加 app 必须自建镜像
