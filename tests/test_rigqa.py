# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function

import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds  # noqa: E402

from rigqa import checks, run  # noqa: E402
from tests import scenes  # noqa: E402

RESULTS = {}


class RigQATest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='rigqa_')
        if isinstance(self.tmp, bytes):
            self.tmp = self.tmp.decode(sys.getfilesystemencoding())

    def tearDown(self):
        cmds.file(new=True, force=True)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def path(self, name):
        return os.path.join(self.tmp, name).replace('\\', '/')

    def build(self, builder, name='scene.ma'):
        builder()
        scenes.save(self.path(name))
        return self.path(name)

    def found(self, report):
        return sorted((f['code'], checks.leaf(f['node']))
                      for f in report['findings'])

    def test_corrupt_file_is_reported(self):
        path = self.path('corrupt.ma')
        scenes.write_corrupt(path)
        report = run.check_file(path)
        self.assertEqual(report['status'], 'load_error')
        self.assertTrue(report['load_error'])
        self.assertTrue(report['source_unchanged'])

    def _damage(self, extra):
        """Cut a valid scene before its last statements, at a line break."""
        path = self.build(scenes.clean)
        with io.open(path, encoding='utf-8') as handle:
            text = handle.read()
        cut = text.index(u'// End of')
        with io.open(path, 'w', encoding='utf-8') as handle:
            handle.write(text[:cut] + extra)
        return run.check_file(path)

    def test_truncated_file_is_an_error(self):
        report = self._damage(u'')
        self.assertEqual(self.found(report), [('TRUNCATED_FILE', '')])
        self.assertEqual(report['status'], 'fail')

    def test_partial_load_is_an_error(self):
        report = self._damage(
            u'setAttr "missing_node.tx" 1;\n// End of scene.ma\n')
        self.assertEqual(self.found(report), [('LOAD_ERRORS', '')])
        self.assertEqual(report['status'], 'fail')

    def test_syntax_error_rejects_the_scene(self):
        report = self._damage(u'garbage (here;\n// End of scene.ma\n')
        self.assertEqual(report['status'], 'load_error')

    def test_nonexistent_file_is_reported(self):
        report = run.check_file(self.path('nope.ma'))
        self.assertEqual(report['load_error'], 'File not found.')

    def test_missing_reference(self):
        asset = self.build(scenes.clean, 'asset.ma')
        cmds.file(new=True, force=True)
        cmds.file(asset, reference=True, namespace='hero')
        cmds.createNode('transform', name='x_set001_GRP')
        scenes.save(self.path('shot.ma'))
        cmds.file(new=True, force=True)
        self.assertEqual(self.found(run.check_file(self.path('shot.ma'))), [])
        os.remove(asset)
        report = run.check_file(self.path('shot.ma'))
        self.assertEqual(self.found(report), [('MISSING_REFERENCE', 'heroRN')])
        self.assertTrue(report['source_unchanged'])

    def test_animated_channels_are_not_reported(self):
        def animated():
            scenes.not_zeroed()
            cmds.setKeyframe('x_spine001_CTRL', attribute='translateX')
        self.assertEqual(self.found(run.check_file(self.build(animated))), [])

        def partly_animated():
            animated()
            cmds.setAttr('x_spine001_CTRL.translateY', 3)
        self.assertEqual(
            self.found(run.check_file(self.build(partly_animated))),
            [('CTRL_NOT_ZEROED', 'x_spine001_CTRL')])

    def test_two_characters_in_a_shot(self):
        clean = self.build(scenes.clean, 'clean.ma')
        stray = self.build(scenes.stray_joint, 'stray.ma')

        def shot(*rigs):
            cmds.file(new=True, force=True)
            for i, rig in enumerate(rigs):
                cmds.file(rig, reference=True, namespace='char%d' % i)
            scenes.save(self.path('shot.ma'))
            return self.found(run.check_file(self.path('shot.ma')))
        self.assertEqual(shot(clean, clean), [])
        self.assertEqual(shot(clean, stray),
                         [('JOINT_OUTSIDE_ROOT', 'l_lost001_JNT')])

    def test_production_case(self):
        from demo import production
        production.FOLDER = self.path('production')
        production.write_all()

        def found(name):
            return self.found(run.check_file(
                '%s/%s.ma' % (production.FOLDER, name)))
        self.assertEqual(found('hero_rig_v001'), [
            ('CONSTRAINT_NO_SOURCE', 'l_hand001_JNT_parentConstraint1'),
            ('CTRL_NOT_ZEROED', 'x_head001_CTRL'),
            ('JOINT_OUTSIDE_ROOT', 'joint1'),
            ('JOINT_SCALE', 'r_arm001_JNT'),
            ('MISSING_TEXTURE', 'x_cloth001_TEX'),
            ('NAME_CONVENTION', 'joint1')])
        self.assertEqual(found('hero_rig_v002'), [])
        self.assertEqual(found('seq010_sh020_anim_v001'),
                         [('MISSING_REFERENCE', 'crateRN')])
        self.assertEqual(found('seq010_sh020_anim_v002'), [])
        production.weapon()
        self.assertFalse(production.group_weapon('v1'))
        production.weapon()
        self.assertTrue(production.group_weapon('v2'))

    def test_every_problem_has_a_title_and_advice(self):
        import re
        from rigqa import advice, markers
        with open(checks.__file__.replace('.pyc', '.py')) as source:
            codes = set(re.findall(r"'([A-Z]{3,}(?:_[A-Z]+)+)'",
                                   source.read()))
        self.assertGreater(len(codes), 8)
        self.assertEqual(sorted(codes - set(advice.ADVICE)), [])
        self.assertEqual(sorted(codes - set(markers.TITLES)), [])

    def test_map_reads_bones_and_controls(self):
        from rigqa import rigmap
        joints, bones, controls = rigmap.read_scene()
        self.assertEqual(len(joints), len(checks.joints()))
        self.assertEqual(len(controls), len(checks.controls()))
        self.assertTrue(all(a in joints and b in joints for a, b in bones))

    def test_panel_lists_errors_first(self):
        from rigqa import panel
        scenes.bad_names()
        status, rows, nodes = panel.collect()
        self.assertEqual(status, 'FAIL')
        self.assertEqual([r.split()[0] for r in rows],
                         ['ERROR', 'ERROR', 'WARNING'])
        self.assertTrue(all(cmds.objExists(n) for n in nodes))

    def test_script_nodes_do_not_run(self):
        marker = self.path('executed.txt')

        def builder():
            scenes.clean()
            cmds.scriptNode(name='x_evil001_SCR', scriptType=1,
                            sourceType='python',
                            beforeScript="open('%s', 'w').close()" % marker)
        path = self.build(builder)
        if os.path.exists(marker):
            os.remove(marker)
        run.check_file(path)
        self.assertFalse(os.path.exists(marker))
        # Positive control: the payload does run when Maya is allowed to.
        cmds.file(path, open=True, force=True, executeScriptNodes=True)
        self.assertTrue(os.path.exists(marker))

    def test_cli_accents_spaces_and_exit_codes(self):
        folder = os.path.join(self.tmp, u'Dise\u00f1o de rig')
        os.mkdir(folder)
        good = os.path.join(folder, u'clean.ma')
        bad = os.path.join(folder, u'bad.ma')
        out = os.path.join(folder, u'report.json')
        shutil.copy(self.build(scenes.clean), good)
        shutil.copy(self.build(scenes.joint_scale), bad)
        broken = os.path.join(folder, u'corrupt.ma')
        scenes.write_corrupt(broken)

        def cli(*args):
            args = [sys.executable, '-m', 'rigqa.run'] + list(args)
            if sys.version_info[0] == 2:
                args = [a.encode(sys.getfilesystemencoding())
                        if not isinstance(a, bytes) else a for a in args]
            return subprocess.call(args)
        self.assertEqual(cli(good, u'--json', out), 0)
        with io.open(out, encoding='utf-8') as handle:
            self.assertIn(u'"status": "pass"', handle.read())
        self.assertEqual(cli(good, bad), 1)
        self.assertEqual(cli(bad, broken), 2)


def _scenario_test(name, builder, expected):
    def test(self):
        report = run.check_file(self.build(builder, name + '.ma'))
        report.pop('sha256')
        RESULTS[name] = report
        self.assertNotIn('load_error', report)
        self.assertEqual(self.found(report), sorted(expected))
        self.assertTrue(report['source_unchanged'])
    return test


for _name, _builder, _expected in scenes.SCENARIOS:
    setattr(RigQATest, 'test_' + _name,
            _scenario_test(_name, _builder, _expected))


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RigQATest)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if len(sys.argv) > 1:
        run.write_json(RESULTS, sys.argv[1])
    maya.standalone.uninitialize()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
