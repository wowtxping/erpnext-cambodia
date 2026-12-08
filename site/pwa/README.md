# Knitwear ERP 独立窗口安装

`manifest.json` 使用 `display: standalone`。Chrome 安装后从 `/desk` 启动。未登录时先显示登录页。站点不注册 Service Worker，也不提供离线缓存。

开发站已通过桌面 Chrome 的安装、启动和关窗重开测试。旧版安卓 Chrome 曾在 WebAPK 冷启动时卡在启动画面，本次没有在受影响设备上复测。

## 更新后自动刷新

站点不靠 Service Worker 更新。`knitwear_qc` 的 `version_guard.js` 在打开、切回前台和前台每 5 分钟时比对前端代码指纹（`knitwear_qc.client_version.get_client_version`），变了就清掉页面缓存并自动刷新一次；表单未保存时只显示「刷新」提示条。见 CHANGELOG 1.3.66。

## 发布静态文件

生产发布须走 [审批流程](../../docs/AGENTS.md)。拉取代码只会更新仓库，不会更新 nginx 读取的站点卷。发布前备份站点卷上的 `public/manifest.json`，然后从**已拉取新提交的仓库根目录**运行：

```sh
sh site/pwa/install.sh
```

脚本将清单、`pwa.js`、`sw.js` 和图标复制到站点卷的 `public/`。不需要重建镜像、运行数据库迁移或重启容器。

如果站点还没有清单链接，在 Website Settings 的 Head HTML 中追加 `head_html.snippet.html`，并在 `site_config.json` 的 `app_include_js` 中追加 `/pwa.js?v=8`。仅改清单不需要改这两处配置。

## 验证

1. 从目标站点读取 `/manifest.json`。确认 `display` 为 `standalone`，`start_url` 为 `/desk`。
2. 用 Chrome 打开登录页，从地址栏安装。关闭独立窗口后，用桌面图标重开。确认没有地址栏，未登录时能正常显示登录表单。
3. 在受影响的旧版安卓设备上单独验证冷启动。桌面 Chrome 的结果不覆盖 WebAPK。

浏览器曾访问过旧清单时，先强制刷新。如果已经创建普通快捷方式，移除旧图标后重新安装。

## 保留旧版 Worker 的恢复脚本

`/sw.js` 只为注销早期注册的 Worker 保留。它不监听 `fetch`，也不缓存请求。不要删除该文件。仍受旧 Worker 控制的浏览器需要下载这个脚本才能恢复。

## 回滚

如果出现启动卡顿，把发布前备份的清单恢复到站点卷的 `public/manifest.json`，并确认 `display` 为 `browser`。保留 `/sw.js`。已经安装的应用不会自动变成普通快捷方式。移除旧应用后，从 Chrome 菜单重新创建快捷方式。
