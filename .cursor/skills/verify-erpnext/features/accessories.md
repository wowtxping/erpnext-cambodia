# 辅料管理

仓库接收辅料，安排质检，集中查询不合格品。

## Sub-features

- `accessories-qc` 检查件号及 QC/QA 双签。
- `accessories-defective` 查整批与零星不合格品。
- `accessories-shelf` 查货架、库存和权限。

## How to get to it (user POV)

从 Desk **辅料管理** 进入 `/desk/accessories-management`、`/desk/accessories-dashboard`、`/desk/accessories-defective`。从 `Production Order` 的辅料按钮打开相关单据。收货确认后从辅料记录进入质检和入库。

## Driving it with Codex 浏览器

前置条件：专用站点已准备合成生产单、辅料类型、正常货位与不合格柜，以及仓库、QC 和 QA 账号。

- 在辅料记录点 `#acc-btn-qc`。新增疵品 4 件后核对第二组默认号为 5。把批次检验为不合格，QC 签名后重开并核对锁定，再由 QA 拒收。回到记录核对不合格柜和未出现入库操作。
- 在 `/desk/accessories-defective` 用 `#acc-df-style` 查该批次。核对整批栏。用 **添加少量不合格辅料** 新建合成记录后在零星栏重查。
- 在 `/desk/accessories-dashboard` 用有权测试账号查看合成批次，再用读取受限账号从同一入口复查可见记录。

## Gotchas

- 整批和零星记录分区展示。各入口分别取证。
- 通过正常流程改变库存或货位。
