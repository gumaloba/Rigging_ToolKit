# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function

import os
import subprocess
import sys
import unittest

import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds  # noqa: E402

from create_group import v1, v2  # noqa: E402
from rigqa.run import write_json  # noqa: E402
from toolreg import cases, run  # noqa: E402


class ToolRegressionTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.report = run.compare('v1', 'v2')
        print('\n' + run.to_text(cls.report))

    def test_v1_passes_every_case(self):
        failures = {k: r['findings']['v1'] for k, r in self.report.items()
                    if r['findings']['v1'] != 'ok'}
        self.assertEqual(failures, {})

    def test_v2_fails_only_where_defects_were_planted(self):
        found = sorted(k for k, r in self.report.items()
                       if r['status'] == 'regression')
        planted = sorted(case for _, case in v2.PLANTED_DEFECTS.values())
        self.assertEqual(found, planted)

    def test_v2_suffix_option(self):
        cmds.file(new=True, force=True)
        cases.control(t=(1, 2, 3))
        self.assertEqual(v2.create([cases.CTRL], suffix='SDK'),
                         ['|l_arm001_SDK'])

    def test_v1_group_satisfies_rigqa(self):
        """Both modules agree on what a correct offset group is."""
        from rigqa import checks
        cmds.file(new=True, force=True)
        cmds.circle(name=cases.CTRL, constructionHistory=False)
        cmds.setAttr(cases.CTRL + '.translateX', 3)
        self.assertEqual(len(checks.run_all()), 2)
        v1.create([cases.CTRL])
        self.assertEqual(checks.run_all(), [])

    def test_classification(self):
        self.assertEqual(run.classify('ok', 'ok'), 'pass')
        self.assertEqual(run.classify('ok', 'x'), 'regression')
        self.assertEqual(run.classify('x', 'ok'), 'fixed')
        self.assertEqual(run.classify('x', 'x'), 'known_failure')

    def test_cli_exit_codes(self):
        def cli(candidate):
            return subprocess.call([sys.executable, '-m', 'toolreg.run',
                                    '--candidate', candidate])
        self.assertEqual(cli('v1'), 0)
        self.assertEqual(cli('v2'), 1)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ToolRegressionTest)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if len(sys.argv) > 1:
        write_json(ToolRegressionTest.report, sys.argv[1])
    maya.standalone.uninitialize()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
