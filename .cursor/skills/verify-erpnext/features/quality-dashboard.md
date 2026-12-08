# 车间质检看板

质检人员查看指定日期的车间质检汇总。

## Sub-features

- `quality-dashboard-open` 确认看板可打开并加载。
- `quality-dashboard-filter` 改日期、刷新并复核测试记录。

## How to get to it (user POV)

从 Desk 的质检入口进入 `/desk/worker-quality-dashboard`。

## Driving it with Codex 浏览器

前置条件：有可读看板的测试账号，以及有合成质检单和无记录的两个日期范围。

- 打开看板，等待日期筛选和汇总出现。
- 在 `.wqd-from`、`.wqd-to` 填开始和结束日期。点击 **刷新 Refresh**。核对汇总变化，并从质检列表复核合成单的日期、组别和数量。
- 改为无数据日期后再刷新，核对空结果和无失败状态。权限检查用另一专用角色重复同一路径。

## Gotchas

- 核对 Asia/Bangkok 时区，避免跨日误差。
- 共享站点只能采集脱敏汇总，不保存真实员工资料。
