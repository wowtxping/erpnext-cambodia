# 本地 Docker 测试环境使用说明（Win11 WSL2 / Ubuntu）


本目录提供与生产 VPS（`frappe/erpnext:v16.62.0` + `hrms v16.60.2` + `mariadb:11.8` + `redis:8.6-alpine`）一致的本地 Docker Compose 运行与测试环境，支持直接导入服务器备份数据并自动做本地隔离清洗。

---

## 一、前置准备

### 1. Windows 11（Docker Desktop + WSL2）

1. 打开 Docker Desktop → Settings → General，确保启用 **Use the WSL 2 based engine**；Settings → Resources → WSL Integration 开启你的 Ubuntu 发行版。
2. 在 Windows 用户目录 `%UserProfile%\.wslconfig` 建议至少预留 6GB 内存（9 个容器同时跑更稳）：
   ```ini
   [wsl2]
   memory=6GB
   ```
   修改后在 PowerShell 执行 `wsl --shutdown` 生效。
3. **在 WSL2 的 Ubuntu 终端内** 克隆仓库（**不要**放进 `C:\` / `/mnt/c`）：
   ```bash
   git clone -b dev https://github.com/wowtxping/erp.git ~/erp
   cd ~/erp
   ```

### 2. Ubuntu 桌面 / 测试 VPS

安装好 Docker Engine 与 `docker compose` v2 后直接克隆 `dev` 分支即可：
```bash
git clone -b dev https://github.com/wowtxping/erp.git ~/erp
cd ~/erp
```

---

## 二、第一次启动（先跑起纯净 ERPNext + 自定义应用）

```bash
chmod +x local/*.sh
./local/up.sh
```

如果需要把原型阶段的 `knitwear_shipping` 也一起安装进本地测试站，可运行：
```bash
./local/up.sh --with-shipping
```

脚本会自动完成：
1. 基于 `frappe/erpnext:v16.62.0` 构建镜像并安装 `hrms v16.60.2`、`fonts-noto-cjk`、`fonts-khmeros`、`knitwear_qc`、`knitwear_shipping`（校验 `assets.json` 完整性）；
2. 启动 `db`、`redis-cache`、`redis-queue`、`backend`、`frontend`、`websocket`、`queue-short`、`queue-long`、`scheduler`；
3. 创建本地站点 `localhost`，安装应用、复制 `site/qc_start.js` 与品牌图片、导入 `fixtures/customisations.json`，设置时区为 `Asia/Bangkok`。

启动完成后在浏览器打开：
- 地址：**`http://localhost:8080`**
- 默认账号：`Administrator` / `admin`（可在 `local/.env` 修改）

---

## 三、导入 VPS 生产备份到本地测试

1. 从生产 VPS 导出备份（按现有备份流程获取以下文件）：
   - `*-database.sql.gz`（必选）
   - `*-files.tar`（或 `.tgz`，公有附件）
   - `*-private-files.tar`（或 `.tgz`，私有附件）
   - `*-site_config_backup.json`（可选，若含 `encryption_key` 建议一起带上）
2. 将备份文件放入 `local/backups/` 目录（该目录已加入 `.gitignore`，不会提交到 Git）。
3. 执行一键恢复（会自动识别 `local/backups/` 中最新的一组备份）：
   ```bash
   ./local/restore-backup.sh
   ```
   若要顺便在恢复后的站点上安装 `knitwear_shipping`：
   ```bash
   ./local/restore-backup.sh --install-shipping
   ```

恢复脚本会自动做以下**安全隔离处理**：
- 将 `host_name` 改为 `http://localhost:8080`（避免跳回 `https://erp.example.com`）；
- 开启 `mute_emails: 1`、关闭 `Email Account` 收发与 `Webhook`、取消待发送邮件队列，并关闭 `scheduler`；
- 保留原备份的 `encryption_key`（如有），补齐跨容器 MariaDB `'%'` 授权并执行 `bench migrate` 与 `clear-cache`。

---

## 四、日常开发与调试常用命令

`local/compose.yaml` 已将 `apps/knitwear_qc` 和 `apps/knitwear_shipping` 直接挂载到容器内：

- **修改 Python 代码后重启应用服务**：
  ```bash
  ./local/dc.sh restart backend queue-short queue-long scheduler websocket
  ```
- **修改 JS 后**：在浏览器按 `Ctrl + Shift + R`（或 ERP 菜单点击 Reload）强刷缓存即可。
- **执行 `bench` 命令**：
  ```bash
  ./local/dc.sh exec backend bench --site localhost list-apps
  ./local/dc.sh exec backend bench --site localhost migrate
  ```
- **运行仓库离线单元测试**：
  ```bash
  python3 -m unittest discover -s tests -q
  python3 -m unittest discover -s apps/knitwear_shipping/tests -q
  ```
- **停止 / 完全清理重建（注意：`-v` 会删掉本地测试库与附件卷，仅用于清理本地测试环境）**：
  ```bash
  ./local/dc.sh down       # 仅停止容器，保留测试数据
  ./local/dc.sh down -v    # 清空本地测试数据卷
  ```
