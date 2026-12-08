# 纱线管理

仓库接收、质检、核对缸差和库存。

## Sub-features

- `yarn-qc` 检查 AQL 编号、理化项目和双签。
- `yarn-shade-late-lot` 检查晚到新缸的更新流程。
- `yarn-stock` 核对库存、货架和权限。

## How to get to it (user POV)

从 Desk 的 **纱线管理** 进入 `/desk/yarn-management` 或 `/desk/yarn-dashboard`。从 `Production Order` 的 **纱线接收** 启动收货，从纱线记录进入质检、缸差表、入库。

## Driving it with Codex 浏览器

前置条件：专用站点有合成生产单、纤维标准、及仓库、QC、QA 和车间角色账号。

- 在 `/desk/yarn-dashboard` 用 `#yarn-f-style` 查合成款号。核对货架和库存，另用 `Yarn Viewer` 或限制了记录读取权限的测试账号复核。
- 从 **纱线接收** 登记同色 A、B 两缸，再点某批次的 `#yarn-btn-qc`。第一组录 4 包后核对第二组默认号为 5。未完成理化时尝试 QC 提交。补齐四项后签名并重开，核对待 QA 状态和数据锁定，再由 QA 审核。
- 通过 `#yarn-btn-shade` 创建并双签 A、B 缸的表。同一生产单补收 C 缸后，从 C 缸再次打开。核对新旧单号、覆盖缸号和旧签名。重复打开仍指向同一新草稿。
- 通过入库、出库和退仓按钮执行双签并重开记录。对比包数、重量和货位。剩余可退包数为 0、重量大于 0 时，校验正数包被拒绝。

## Gotchas

- 缸差表需要至少两个缸号和测试照片。缺少前置数据时记录阻塞。
- 实测含水或回潮率为 0% 时需勾选确认。
