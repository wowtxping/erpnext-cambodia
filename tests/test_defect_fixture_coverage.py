"""Defect master export and dependency-order restoration contract."""
import ast
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]

class DefectFixtureCoverage(unittest.TestCase):
    def test_export_includes_all_defect_masters(self):
        tree=ast.parse((ROOT/'scripts/export_customisations.py').read_text())
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='dump']
        self.assertTrue(any(n.args and isinstance(n.args[0],ast.Constant) and n.args[0].value=='QC Defect' and isinstance(n.args[1],ast.Dict) and not n.args[1].keys for n in calls),'QC Defect records must be exported, not only their DocType')
    def test_import_restores_defects_after_schema(self):
        tree=ast.parse((ROOT/'scripts/import_customisations.py').read_text())
        order=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='order' for t in n.targets))
        self.assertIn('QC Defect',order)
        self.assertGreater(order.index('QC Defect'),order.index('Custom Field'))

if __name__=='__main__':unittest.main()
