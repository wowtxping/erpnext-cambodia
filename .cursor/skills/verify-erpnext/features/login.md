# 登录与账号入口

用户从本地登录页进入 Desk，或进入密码找回和邮件链接登录入口。

## Sub-features

- `login-guest-route` 从站点首页打开登录表单。
- `login-recovery-navigation` 打开找回密码页并返回登录表单。
- `login-remember-session` 用合成账号验证浏览器勾选状态和服务端会话。

## How to get to it (user POV)

- 打开 `http://127.0.0.1:8080/` 或 `http://127.0.0.1:8080/login`。
- 登录页上的 `Forgot password?` 与 `Login with Email Link` 打开对应表单。

## Driving it with Codex 浏览器

前置条件：验证标签页未登录。记住我验证另需可丢弃的本地测试账号和专用浏览器会话。

- 打开首页，获取快照。观察 `Sign In`、`Email / Username`、`Password` 和 `#login_remember_me`。
- 点击链接 `Forgot password?`。观察地址以 `#forgot` 结尾，登录密码字段隐藏，找回表单可见。用浏览器返回按钮或 `Back to sign in` 回到登录页。确认密码输入和 `Continue` 恢复。
- 点击 `Login with Email Link`，观察 `Send login link`，再点 `Login with password`，确认重新显示 `Continue` 和密码输入。
- 验证记住我变更时，先读页面中包含 `login_remember_me.js` 的脚本 URL，与当前代码比对。勾选记住我，用合成账号正常登录并验证新标签页可进入 Desk。退出再访问登录页，以用户名仍可回填、表单不回填密码和旧密码存储键已清除为证据。浏览器密码管理器可能单独回填，应使用未保存密码的测试账号。证据只记录是否存在，不记录密码、存储值或 Cookie。

## Gotchas

- 恢复账号与邮件链接旅程只进入表单就可验证导航。提交会触发另一条邮件工作流。
- 页面可打开时仍须单独核对资源版本。旧版资源给出的观察不能证明工作区修复。
