# Knitwear ERP for Android

Kotlin 与 Android System WebView 外壳。APK 负责启动、导航、权限和错误恢复。业务页面、表单、移动端布局、打印格式和业务翻译继续由 ERPNext 与 Custom App 在服务器端提供。网页更新沿用现有发布流程，服务器端 `site/pwa` 可继续采用当前快捷方式方案，APK 无需等待 WebAPK 安装或 Service Worker。

## 构建

需要 JDK 17 或更新版本、Android SDK Platform 36 与 Build Tools 36.0.0。最低支持 Android 8.0（API 26）。用 Android Studio 打开本目录，或在 Windows 本地磁盘或装有 Linux Android SDK 的 WSL 中运行 Gradle Wrapper。

| 构建 | 应用 ID | 默认入口 |
| --- | --- | --- |
| `assembleDebug` | `com.example.erp.debug` | `http://localhost:18765/desk` |
| `assemblePreview` | `com.example.erp.preview` | `https://erp.example.com/desk` |
| `assembleRelease` | `com.example.erp` | `https://erp.example.com/desk` |

从 `android/` 运行 `./gradlew assembleDebug assembleRelease lint`，Windows 使用 `gradlew.bat`。APK 位于 `app/build/outputs/apk/`。正式版产物需要用组织保管的发布密钥签名，后续版本沿用同一签名并递增 `versionCode`。密钥与密码由发布环境提供。

运行 `./gradlew assemblePreview` 可生成直接连接 ERP 服务器的手机测试包。测试包使用 Gradle 的调试密钥签名，采用正式版的 HTTPS 配置，应用名显示为 Knitwear ERP。测试包保留独立应用 ID，可覆盖安装此前的测试版。

## 隔离验证

从 `android/` 启动模拟站。它只在主机回环地址监听并使用合成数据。

```sh
python tests/mock_site.py
```

在另一终端选择测试模拟器或已授权的 Android 设备，执行以下命令。有多个设备时给每条 `adb` 命令添加 `-s <serial>`。

```sh
adb reverse tcp:18765 tcp:18765
adb install -r app/build/outputs/apk/debug/app-debug.apk
adb shell am start -n com.example.erp.debug/com.example.erp.MainActivity
```

验证登录、打开检验页和系统返回、后台恢复、进程重启后的 Cookie、退出后返回、断网重试、附件选择与下载、摄像头授权。可用 `-PerpLabOrigin=https://<隔离测试域名>` 重新构建调试版，接入部署了同版 ERPNext 和 Custom App 的测试站。正式试发前，在该站用测试账号验收质检草稿、签名、照片、打印预览与员工角色权限。测试结束可用 `adb reverse --remove tcp:18765` 取消转发。

多站点会话测试可在另一个终端运行 `python tests/mock_site.py --port 18766`，并执行 `adb reverse tcp:18766 tcp:18766`。在调试包内添加 `http://localhost:18766`。两个站同属 `localhost`，分别登录、切换和退出，用于确认即使域名相同、端口不同，会话也各自独立。调试包仅在本机 `localhost` 允许 HTTP。

## 使用行为

- 登录页顶部显示当前服务器。点击左侧地球图标可切换已保存的地址或添加自己的 ERPNext HTTPS 地址。输入域名可省略 `https://`，也可粘贴站点的 `/login` 地址。点击右上角版本号可查看最近三个版本的日期和更新内容。应用记住地址和上次选择。进入业务页后隐藏服务器栏，加载失败时仍可从错误页选择服务器。
- 自定义站点各有独立的 Android WebView 配置文件，Cookie 和本地网页数据各自保存。原默认站点保留原有会话。切换会关闭当前网页及其返回历史，切回时恢复目标站点仍有效的会话。较旧的 Android System WebView 若缺少多配置文件支持，更新后可使用自定义站点。
- 系统返回优先走 WebView 历史，因此保留仓库中质检单和款号计件审批的草稿返回拦截。到达历史起点后将应用移至后台。旋转、分屏和键盘尺寸变化保留当前网页。
- 登录与退出使用 ERPNext 的网页流程和 Cookie。会话有效期由服务器决定，应用在进入或离开登录页时清理导航历史。共享设备交接班时请在 ERP 菜单中退出，避免下一班沿用会话。
- 原生提示按 Android 系统或应用语言显示简体中文、英文和高棉文。业务界面的语言由 ERP 用户设置和站点翻译覆盖，需在隔离站用三个语言的测试账号核对。表单跟随网页的响应式布局，支持横竖屏。
- 正式包的网页主框架只打开当前服务器的 HTTPS 同源地址。用户主动打开的外部 HTTPS 链接需确认后交给系统浏览器。自定义 ERP 同源网页第一次请求摄像头时，应用会显示请求的服务器地址并征得用户同意。上传由系统文件选择器授权，下载需先选保存位置，限制同源且单文件最多 100 MiB。保存后的文件由所选文档提供方管理。
- 应用沿用服务器的 HTTP 缓存策略。加载失败时提供原生重试入口，重新打开工作台。网页渲染进程退出后可重建 WebView。截图、录屏和最近任务缩略图由 Android 系统处理。应用数据备份保持关闭。
- 在 Frappe 文档的打印预览里点击「打印」或「PDF」，App 优先用当前显示的报告 HTML 打开 Android 系统打印。选择「另存为 PDF」后选择保存位置。报告未显示时尝试按现有方式重新加载预览。Frappe 配置的服务器网络打印流程仍由 ERP 处理。
