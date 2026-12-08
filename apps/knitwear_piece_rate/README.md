# Knitwear Piece Rate (款号计件单价审批与生产计件成本)

第一阶段（v0.1.0）：独立自定义应用，直接关联现有 `Production Order`（生产单）与客人款号（`style_no`），在「生产（Manufacturing）」页面提供两个独立入口：

1. **款号计件单价审批 (`Style Piece Rate Approval`)**
2. **生产计件成本 (`Production Piece Cost`)**

## 角色与权限映射

本应用仅创建以下独立角色，**不会自动给任何现有线上用户分配角色**，也不会修改 `Production Order` / `Customer` / `Supplier` 核心单据结构：

| 角色名称 | 说明 | 职责与限制 |
|---|---|---|
| `Piece Rate Knitting Supervisor` | 织机计件主管 | 仅可查看本人创建/提交的 `织机` 工序单价，不可查看其他主管单据，跨部门读写与送审均被拦截 |
| `Piece Rate Linking Supervisor` | 缝盘计件主管 | 仅可查看本人创建/提交的 `缝盘` 工序单价，不可查看其他主管单据，跨部门读写与送审均被拦截 |
| `Piece Rate Finishing Supervisor` | 后整计件主管 | 仅可查看本人创建/提交的 `后整` 工序单价，不可查看其他主管单据，跨部门读写与送审均被拦截 |
| `Piece Rate Manager` | 计件审批经理 | 可查看全部提交单并执行 `批准` / `退回`（退回必填原因）；不可自批（不能审批自己创建或送审的单据），不可在待审批状态下直接修改提报价格 |
| `Piece Rate Cost User` | 生产计件成本员 | 仅可查看已批准单价，并创建、计算及提交 `生产计件成本` 批次锁价单 |

> **关联基础档案只读权限提示**：新建或配置测试/试测账号时，除上述计件角色外，还需确保账号对 `Production Order`、`Customer`、`Supplier` 与 `Currency` 具备只读访问权限（例如可叠加现有只读角色 `GM Viewer`，或由管理员在 Role Permissions Manager 按需授予只读权限）。

## 第一阶段边界声明

- 仅支持 `USD` 币种与单工序内做 / 单工序外发报价（外发必填供应商）。
- 不发工资、不生成应付发票（Purchase Invoice）、不自动财务过账。
- 不依赖 BOM、Work Order 或 Job Card。
- 实际结算数量来源、多工序外发打包价及按款号/部门汇总报表将在第二阶段确认口径后接入。
