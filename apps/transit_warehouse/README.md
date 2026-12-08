# 中转仓（transit_warehouse）

外发到织机 / 缝盘 / 后整各组别，再从组别收回，随时看每个组别还欠多少。

## 入口

- 主页：`/desk/transit-home`（桌面图标「中转仓」→「中转仓（发货 / 收货）」）。
- 顶部筛选：款号 / 生产单号、组别（多选，织机组别 / 缝盘后整组别）、工序（多选）、今天 / 本周 / 本月、发出日期（自定义时间段），区域和组别标题栏合计随日期范围重算、发出时间排序、有欠数 / 已收齐 / 全部。
- 发货：① 选织机 / 缝盘 / 后整 → ② 搜索组别（输入代码只显示匹配的，回车或点选）→ ③ 外发列表：款号（点击搜索）、工序（点击选择，可添加新工序）、订单数（参考）、外发数量（手填），可添加多行，可选填包数、车牌号。底部先「保存」成发货单草稿，保存后按钮变「提交」→ 触屏签名 →「确认发货」：发货单锁定、状态「在途」，每行生成一张外发单。只有经理能取消。
- 外发签收：一次性链接 / 二维码签收已停用（v1.3.41），确认发货后由分厂收货员登录 App 签收。旧链接只显示「已停用」。
- 分厂签收：在「分厂」（`Transit Factory`）登记分厂负责的类别 + 组别和收货员账号。收货员登录后主页只显示发给自己分厂的发货单（待签收 / 已签收），签名签收。别的分厂的看不到、签不了。
- 收货：搜款号 / 组别 / 工序 / 单号，或直接点主页卡片 → 填本次收回，外发单有细数时可按细数收。不能收超过欠数。按钮是「签字收货」：收货人触屏签名后才收货，没签名不能收（后台也拦）。
- 收片（国内来片）：主页第三个按钮。选款号 → 多条 组别（JTL / CN）+ 类型（织片 / 成衣）+ 颜色（可不填）+ 件数 → 保存成收片单。只是记录，不影响外发欠数。
- 已外发明细：三大区域（手机上是三个按钮切换），区域内按组别分组（顺序同质检单组别弹窗），卡片显示已外发、已收回、欠数，默认按发出时间新→旧。

## 数据

- `Transit Process` 工序（和计件单价无关）。缝盘工序清单在 `rules.LINKING_PROCESSES`（补丁 `linking_processes_v1` 同步，不停用清单外的）；后整工序清单在 `rules.FINISHING_PROCESSES`，补丁 `finishing_processes_v2` 同步（清单外的后整工序停用）。可空区域 = 通用。发货时工序框可下拉筛选，输入新名称点「添加新工序」即可新增。
- `Transit Shipment` 发货单（可提交）+ `Transit Shipment Item` 明细。状态 草稿 → 在途 → 已签收 / 已取消；发货人签名、收货人签名、签收时间、包数、车牌号、最多两张照片（`photo_1`/`photo_2`，私有文件）都存在单上。组别转发也是一张发货单：`is_transfer`=1，记 `from_group` / `from_factory`，明细记 `source_dispatch`。签名裁到墨迹、最大 480×240、4 级灰度 PNG（约 2–3KB）。
- `Transit Factory` 分厂 + `Transit Factory Group`（类别、组别）+ `Transit Factory Member`（收货员）。
- `Transit Dispatch` 外发单 + `Transit Dispatch Item` 细数。由发货单生成（`shipment`、`sign_status`），生成后不能改。组别转发生成的外发单记 `source_dispatch` / `from_group`；原外发单 `transferred_qty` = 转出合计，欠数 = 外发 − 已收回 − 转出。
- `Transit Receipt` 收货单 + `Transit Receipt Item` 细数。保存后自动更新外发单的已收回、欠数、收回状态。必须有收货人签名（`receiver_signature`），记录签字人、签字时间，签名保存后不能改。

- `Transit Piece Arrival` 收片单（国内来片，SP-）+ `Transit Piece Arrival Item`（组别、类型、颜色、件数）。合计件数自动算，同组别 + 类型 + 颜色合并。

## 角色

- `Transit Warehouse User`（中转仓-收发员）：保存 / 提交发货单、收货、新增工序。不能取消发货单，不能直接建或改外发单。
- `Transit Factory Receiver`（中转仓-分厂收货员）：只读、只看自己分厂的发货单（含本分厂组别转出的），可签收；签收后可把还欠的货转发给同类别、已登记分厂的别的组别（`api.factory_transfer`）。由「分厂」保存时自动加。
- `Transit Warehouse Manager`（中转仓-主管）：全部权限，含取消发货单、删除。
- `Manufacturing Manager` 只读。安装时给两个角色加生产单读取权限。

## 测试

`python3 -m unittest discover -s apps/transit_warehouse/tests -p 'test_*.py'`
