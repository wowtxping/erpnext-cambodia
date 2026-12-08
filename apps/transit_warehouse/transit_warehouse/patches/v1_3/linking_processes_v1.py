"""缝盘工序补上 Ping 2026-12-06 的发出工序清单；后整工序排序跟着往后挪。"""

from transit_warehouse.install import sync_finishing_processes, sync_linking_processes


def execute():
	sync_linking_processes()
	sync_finishing_processes()
