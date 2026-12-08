# 生产完工

部门主管登记交接，经理审批或退回完工单。

## Sub-features

- `completion-stage` 验证草稿和部门签名流转。
- `completion-manager` 验证退回及审批。
- `completion-pdf` 验证单页 A4 下载。

## How to get to it (user POV)

从 Desk **完工单管理**、Manufacturing 工作区或 `/desk/completion-order` 进入。从 `Production Order` 也可点 **查看完工单** 或 **新建完工单**。

## Driving it with Codex 浏览器

前置条件：合成生产单具备对应工序，准备部门主管和经理账号。导出需要已审批的测试单。

- 从生产单新建完工单，核对预填款号和起始部门。填组别和数量，点 `#co-btn-save-draft`，从列表重开核对。用 `#co-btn-sign-submit` 签字，由下一部门主管重新打开并核对轮转及前序数量。
- 用经理账号在待审批单点 `#co-btn-mgr-return` 选择部门与原因。由该部门重新打开核对原因，完成复审后点 `#co-btn-mgr-approve`。
- 从 `#co-btn-export-pdf` 下载文件，打开并核对为一页、合成单号及签名可见。

## Gotchas

- 经理与部门主管使用不同测试账号，分别验证页面入口。
- 移动端在 390×844 和 360×740 核对差额、按钮和页面宽度。
