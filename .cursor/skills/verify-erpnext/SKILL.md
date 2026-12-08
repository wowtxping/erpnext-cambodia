---
name: verify-erpnext
description: "用真实浏览器验证 ERPNext 本地站点的登录、生产完工、纱线、辅料和质检看板。适用于改动后的端到端检查、权限回归和 360–390px 移动端验收。"
---

# 验证 ERPNext

先读仓库根目录 `AGENTS.md` 和 `docs/AGENTS.md`，然后从 [功能地图](features/README.md) 选择所有受改动影响的入口。主要界面是浏览器中的登录页和 Frappe Desk。Bench 用于启动、迁移及只读取证。仓库另有 Android、API 和离线测试，本技能覆盖 Web 工作流。

## Launch

运行位置是 WSL Ubuntu 项目根目录 `~/erp`。只使用仓库的 `local/compose.yaml` 和本机 Docker。首次启动前先执行 Doctor 中的 Docker 端点核对。在 Windows 上打开了登录页，也不能据此认定 Docker 容器和代码版本正确。

- **已有实例**。默认复用 `http://127.0.0.1:8080` 做只读检查。先运行 Doctor。已有实例正在被使用时，保留既有进程、浏览器会话和数据。
- **首次启动**。在专用本机开发环境确认 Compose 项目 `knitwear-erp-local`、端口 8080 及其命名卷没有被另一轮测试占用。按 `local/.env.example` 配置仅供本地使用的 `local/.env`，保留 `SITE_NAME=localhost` 和 `HTTP_PORT=8080`。查看 `local/README.md` 的首次启动段落。在项目根目录运行：

  ```bash
  bash local/up.sh
  ```

  脚本构建镜像并启动服务。空卷时创建 `localhost`、安装 App、导入定制、设置时区和停用邮件及调度。业务单据及跨角色账号仍需为对应旅程准备。纱线、辅料、完工及质检预置项以当前安装钩子为准。启动后登录 Desk，打开受影响的列表或工作区，等首屏数据和操作可用。仅看到 `Ready! Open:` 或 HTTP 200 时，记录为启动信号。
- **验证当前改动**。已有站点时，`up.sh` 会跳过建站。涉及 DocType 或补丁时，在确认是专用本地站点后运行 `./local/dc.sh exec -T backend bench --site localhost migrate`；Python 变更按根目录规范重启相应服务；按需运行 `./local/dc.sh exec -T backend bench --site localhost clear-cache` 并重新加载页面。记录实际运行的命令。确认受影响资源和字段已上线到本地实例。
- **隔离**。包装脚本固定使用 Compose 项目名，换端口或复制 checkout 仍可能共享卷。同一 Docker 环境一次只运行一个项目实例。并行写入测试使用独立开发环境和 Docker 引擎，以及各自的测试账号和单据。浏览器会话以 `http://127.0.0.1:8080` 为准；`http://localhost:8080` 的 Cookie 和存储属于另一来源。生产、演练及生产备份不用于本技能。

## Doctor

在启动前出现环境异常，或要把已有站点用于当前改动验证时，先运行以下只读检查。它要求 `local/.env` 已存在，以免包装器在检查时创建它。

```bash
(
  set -eu
  test -f local/.env
  if [ -n "${DOCKER_CONTEXT:-}" ]; then
    docker_endpoint="$(docker context inspect "$DOCKER_CONTEXT" --format '{{.Endpoints.docker.Host}}')"
  elif [ -n "${DOCKER_HOST:-}" ]; then
    docker_endpoint="$DOCKER_HOST"
  else
    docker_endpoint="$(docker context inspect --format '{{.Endpoints.docker.Host}}')"
  fi
  case "$docker_endpoint" in
    unix:///var/run/docker.sock|unix:///run/user/*/docker.sock|unix://*/.docker/desktop/docker.sock) ;;
    *) printf 'Expected a local Docker socket.\n' >&2; exit 1 ;;
  esac
  ./local/dc.sh ps backend frontend
  test "$(./local/dc.sh port frontend 8080)" = '127.0.0.1:8080'
  ./local/dc.sh exec -T backend bench version
  ./local/dc.sh exec -T backend bench --site localhost list-apps
  git rev-parse --short HEAD
  git status --short --untracked-files=normal
  curl --noproxy '*' --fail --silent --show-error --max-time 10 -o /dev/null \
    -w 'HTTP %{http_code}\n' http://127.0.0.1:8080/
)
```

确认两个服务在运行，端口匹配，`list-apps` 包含旅程需要的 App。记录版本和工作区状态。要验证某次改动，还要检查它在页面中的标志。例如登录脚本 URL 的版本号应匹配 `apps/knitwear_qc/knitwear_qc/hooks.py`，经迁移的字段应在对应表单可见。最后用专用本地账号登录并打开目标页，确认权限和 UI 都可用。账号密码从本机配置或用户已登录会话取得。禁止打印 `local/.env`、站点配置或 Cookie。若命令通道无法访问 WSL/Docker，但浏览器能看到登录页，可验证公开登录旅程。记录容器归属、迁移及已登录功能仍未验证。

## Drive

使用 Codex 浏览器工具打开本地 URL，获取新的 DOM 或无障碍快照。用角色和可访问名称定位控件，必要时用功能地图列出的稳定 ID。只在浏览器工具许可的页面范围内读 DOM。填入合成测试数据。密码、验证码和可能触发邮件的操作遵守当前浏览器工具授权。需要手动登入时交由用户。移动验收用浏览器可用的 viewport 功能设置 `390×844` 和 `360×740`，分别看真实渲染并用 `document.documentElement.scrollWidth <= document.documentElement.clientWidth` 验证页面宽度。结束时恢复 viewport。

真正的用户路径从页面、按钮和表单进入。用另一处可读页面复核持久化结果。离线测试、Bench 和只读查询可以佐证。模拟外部服务、直接设置状态和内部方法调用不能代替浏览器流程。测试权限只用隔离站点中角色最小的合成账号，通过正常 UI 核对允许和拒绝结果。

## Evidence

用每次唯一的运行目录 `local/tmp/verify-erpnext/<运行号>/` 保存证据，此目录已被 Git 忽略。记录功能 ID、入口、访问 URL、版本和角色，以及操作前状态、实际操作、操作后状态与第二入口复核。可保留脱敏 DOM 摘要、截图、错误日志摘要、PDF 页数和库存差额。工具只能展示截图时，在运行摘要记录对应工具观察。证据文件只含合成数据或脱敏摘要。没有观察到的检查写为阻塞并注明原因，不标为通过。为测试触发的外部边界须用专用环境，验证邮件、上传和其他外发副作用确实在预期范围内。

## Cleanup

关闭本轮新开的验证标签页，恢复临时 viewport。共享站点仅跑只读流程。专用站点的写入测试用本轮专属编号，按依赖逆序通过应用正常操作撤销并清理可安全删除的测试草稿或附件。已签单据如果没有受支持的撤销路径，留在专用站点并记录编号和状态。只在本轮独占且亲自启动的 Compose 环境执行 `./local/dc.sh down`。保留已有容器和命名卷，禁止 `down -v`、按名称批量结束进程或删除历史数据。清理后确认运行目录下的证据文件仍可读。

## Helpers

现有脚本入口为 `bash local/up.sh` 和 `bash local/dc.sh ps backend frontend`。离线回归入口及前置条件见根目录 `AGENTS.md`。技能无额外安装依赖。功能变更后可用 `maintain-verification-skill` 校对地图及真实入口。
