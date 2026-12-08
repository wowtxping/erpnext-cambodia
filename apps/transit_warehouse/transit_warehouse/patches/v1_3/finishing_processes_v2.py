"""后整工序换成 Ping 2026-12-05 给的清单；旧的后整工序停用（旧外发单 / 收货单照常显示）。"""

from transit_warehouse.install import sync_finishing_processes


def execute():
	sync_finishing_processes()
