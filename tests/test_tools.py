# -*- coding: utf-8 -*-
"""Rig Cleaner, Mirror Pose, rule profiles and 3D labels."""
from __future__ import absolute_import, division, print_function

import io
import os
import shutil
import sys
import tempfile
import unittest

import maya.standalone
maya.standalone.initialize(name='python')
import maya.cmds as cmds  # noqa: E402

from demo import production  # noqa: E402
from mirror_pose import tool  # noqa: E402
from rig_cleaner import cleaner  # noqa: E402
from rigqa import checks, markers, run  # noqa: E402
from tests import scenes  # noqa: E402

RESULTS = {}
ALL = cleaner.DEFAULT + ('scripts',)


def control(name, parent=None, rotate=(0, 0, 0), scale=(1, 1, 1)):
    """A control under an offset group that carries the orientation."""
    group = cmds.createNode('transform', name=name + '_OFF',
                            **({'parent': parent} if parent else {}))
    cmds.setAttr(group + '.rotate', *rotate)
    cmds.setAttr(group + '.scale', *scale)
    ctrl = cmds.circle(name=name + '_CTRL', constructionHistory=False)[0]
    return cmds.parent(ctrl, group, relative=True)[0]


class ToolsTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix='rigqa_')
        if isinstance(cls.tmp, bytes):
            cls.tmp = cls.tmp.decode(sys.getfilesystemencoding())
        cls.tmp = cls.tmp.replace('\\', '/')
        production.FOLDER = cls.tmp + '/production'
        production.write_all()

    @classmethod
    def tearDownClass(cls):
        cmds.file(new=True, force=True)
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        cmds.file(new=True, force=True)
        checks.use_profile('lab')

    def tearDown(self):
        checks.use_profile('lab')

    def rig(self, name='hero_rig_v002'):
        path = '%s/%s.ma' % (production.FOLDER, name)
        run._open(path)
        return path

    def codes(self):
        return sorted((f['code'], checks.leaf(f['node']))
                      for f in checks.run_all())

    def record(self, name, status, details=()):
        RESULTS[name] = {'status': status, 'findings': list(details)}

    # Profiles

    def test_profile_accepts_another_naming(self):
        cmds.createNode('joint', name='x_root_JNT')
        group = cmds.createNode('transform', name='l_armIKCTRL_GRP')
        cmds.circle(name='l_armIK_CTRL', constructionHistory=False)
        cmds.parent('l_armIK_CTRL', group)
        self.assertEqual(self.codes(), [
            ('CTRL_NO_OFFSET', 'l_armIK_CTRL'),
            ('NAME_CONVENTION', 'l_armIK_CTRL'),
            ('NAME_CONVENTION', 'x_root_JNT')])
        checks.use_profile('flexible')
        self.assertEqual(self.codes(), [])

    def test_flexible_profile_still_finds_stray_joints(self):
        checks.use_profile('flexible')
        group = cmds.createNode('transform', name='x_modules_GRP')
        root = cmds.createNode('joint', name='x_root_JNT', parent=group)
        cmds.createNode('joint', name='x_spine_JNT', parent=root)
        cmds.createNode('joint', name='l_arm_JNT', parent=group)
        self.assertEqual(self.codes(), [])
        cmds.createNode('joint', name='x_lost_JNT')
        self.assertEqual(self.codes(), [('JOINT_OUTSIDE_ROOT', 'x_lost_JNT')])

    def test_side_name_typo(self):
        for name in ('l_footFron001', 'r_footFront001', 'l_toe001',
                     'r_toe002', 'r_sword001'):
            control(name)
        found = self.codes()
        self.record('side_name', 'found', found)
        self.assertEqual(found, [('SIDE_NAME_MISMATCH',
                                  'l_footFron001_CTRL')])

    def test_skin_without_mesh(self):
        self.rig()
        self.assertEqual(self.codes(), [])
        skin = cmds.ls(type='skinCluster')[0]
        members = cmds.listConnections(skin, type='objectSet')[0]
        cmds.sets(clear=members)
        found = self.codes()
        self.record('skin', 'found', found)
        self.assertEqual(found, [('SKIN_NOT_WORKING', skin)])

    def newer(self):
        """The dirty rig, as if a future Maya had saved it."""
        with io.open('%s/hero_rig_dirty_v001.ma' % production.FOLDER,
                     encoding='utf-8') as handle:
            text = handle.read()
        year = cmds.about(version=True)[:4]
        old = u'fileInfo "version" "%s' % year
        self.assertIn(old, text)
        path = self.tmp + '/newer.ma'
        with io.open(path, 'w', encoding='utf-8') as handle:
            handle.write(text.replace(old, u'fileInfo "version" "2099'))
        return path

    def test_file_from_a_newer_maya(self):
        path = self.newer()
        run._open(path)
        self.assertIn(('NEWER_MAYA', ''), self.codes())
        with self.assertRaises(ValueError):
            cleaner.clean_copy(path, self.tmp + '/newer_clean.ma')
        self.assertFalse(os.path.exists(self.tmp + '/newer_clean.ma'))

    # 3D labels

    def test_labels_are_never_saved(self):
        self.rig('hero_rig_v001')
        cmds.file(modified=False)
        found = checks.run_all()
        shown = markers.show(found)
        self.record('labels', 'ok', shown)
        self.assertEqual(shown, [
            'Constraint without driver', 'Control left posed',
            'Missing texture', 'Stray joint', 'Wrong joint scale',
            'Wrong name'])
        self.assertFalse(cmds.file(query=True, modified=True))
        self.assertEqual(checks.run_all(), found)
        path = self.tmp + '/labels.ma'
        cmds.file(rename=path)
        cmds.file(save=True, force=True, type='mayaAscii')
        with io.open(path, encoding='utf-8') as handle:
            self.assertNotIn(u'rigQa', handle.read())
        markers.clear()
        self.assertEqual(cmds.ls('rigQa*'), [])

    # Rig Cleaner

    def test_clean_copy(self):
        source = '%s/hero_rig_dirty_v001.ma' % production.FOLDER
        target = self.tmp + '/clean.ma'
        result = cleaner.clean_copy(source, target, ALL)
        self.record('clean', 'ok', sorted(result['before'].items()))
        self.assertEqual(result['before'], {
            'unknown': 30, 'plugins': 1, 'scripts': 18, 'shading': 48,
            'namespaces': 0})
        self.assertEqual(set(result['after'].values()), {0})
        self.assertEqual(result['changed'], [])
        self.assertTrue(result['source_unchanged'])
        self.assertLess(result['size_after'], result['size_before'])
        self.assertEqual(run.check_file(target)['status'], 'pass')
        with self.assertRaises(ValueError):
            cleaner.clean_copy(source, target)

    def test_scripts_are_kept_unless_chosen(self):
        source = '%s/hero_rig_dirty_v001.ma' % production.FOLDER
        result = cleaner.clean_copy(source, self.tmp + '/scripts.ma')
        self.assertEqual(result['after']['scripts'], 18)

    def test_used_shading_is_kept(self):
        cmds.polyCube(name='x_box001_GEO')
        group = production._material('x_used001', (1, 0, 0))
        cmds.sets('x_box001_GEO', forceElement=group)
        production._material('x_unused001', (0, 1, 0))
        # This texture has no material, but a deformer reads it.
        cmds.shadingNode('ramp', asTexture=True, name='x_wave001_TEX')
        deformer = cmds.textureDeformer('x_box001_GEO')[0]
        cmds.connectAttr('x_wave001_TEX.outColor', deformer + '.texture')
        cleaner.remove()
        self.assertTrue(cmds.objExists('x_used001_MAT'))
        self.assertTrue(cmds.objExists('x_wave001_TEX'))
        self.assertFalse(cmds.objExists('x_unused001_MAT'))

    def test_a_broken_copy_is_noticed(self):
        self.rig()
        before = cleaner.signature()
        self.rig()
        self.assertEqual(cleaner.differences(before, cleaner.signature()), [])
        self.rig()
        # Only visible when the rig is posed.
        cmds.delete(cmds.listRelatives('l_hand001_JNT',
                                       type='parentConstraint'))
        changed = [checks.leaf(n) for n in
                   cleaner.differences(before, cleaner.signature())]
        self.assertIn('l_hand001_JNT', changed)

    # Mirror Pose

    def assert_symmetric(self, joints):
        for name in joints:
            left, right = [cmds.xform(s + name, query=True, worldSpace=True,
                                      translation=True) for s in ('l_', 'r_')]
            for a, b in zip((-left[0], left[1], left[2]), right):
                self.assertAlmostEqual(a, b, places=3)

    def test_mirror_production_rig(self):
        self.rig()
        production.fight_pose()
        result = tool.mirror('l')
        self.record('mirror', 'ok', sorted(checks.leaf(c)
                                           for c in result['done']))
        self.assertEqual((result['no_partner'], result['blocked']), ([], []))
        self.assert_symmetric(['hand001_JNT', 'arm002_JNT', 'foot001_JNT',
                               'leg002_JNT'])
        self.assertAlmostEqual(cmds.getAttr('l_arm001_CTRL.rotateZ'), 62)

    def test_mirror_any_orientation(self):
        """Same axes, mirrored axes, negative scale and unrelated axes."""
        for right in (((0, 0, 0), (1, 1, 1)), ((180, 0, 0), (1, 1, 1)),
                      ((0, 0, 0), (-1, 1, 1)), ((25, -40, 70), (1, 1, 1))):
            cmds.file(new=True, force=True)
            left = control('l_a001')
            cmds.setAttr(control('r_a001', None, *right) + '.rotateOrder', 3)
            for side in 'lr':
                cmds.createNode('joint', name=side + '_tip001_JNT')
                cmds.xform(side + '_tip001_JNT', worldSpace=True, translation=(
                    2 if side == 'l' else -2, 1, .5))
                cmds.parentConstraint(side + '_a001_CTRL',
                                      side + '_tip001_JNT',
                                      maintainOffset=True)
            cmds.setAttr(left + '.rotate', 30, -20, 50)
            cmds.setAttr(left + '.translate', .4, .3, -.2)
            tool.mirror('l')
            self.assert_symmetric(['tip001_JNT'])

    def test_rest_pose_is_required_and_used(self):
        left = control('l_a001')
        right = control('r_a001')
        cmds.setAttr(right + '.scaleZ', -1)
        cmds.setAttr(right + '.rotateY', 180)
        with self.assertRaises(tool.NeedsRestPose):
            tool.mirror('l')
        with self.assertRaises(tool.NeedsRestPose):
            tool.reset()
        self.assertEqual(tool.save_rest(), 2)
        cmds.setAttr(left + '.rotate', 10, 20, 30)
        tool.mirror('l')
        self.assertEqual(cmds.getAttr(right + '.scaleZ'), -1)
        tool.reset()
        self.assertEqual([round(v, 4) for v in
                          cmds.getAttr(right + '.rotate')[0]], [0, 180, 0])
        cmds.file(new=True, force=True)  # the rest pose belongs to one scene
        self.assertEqual(tool._rest_of('|x')['rotate'], (0.0,) * 3)

    def test_flip_twice_returns_to_the_start(self):
        self.rig()
        production.fight_pose()

        def values():
            return [round(v, 3) + 0 for c in checks.controls()
                    for a in ('translate', 'rotate')
                    for v in cmds.getAttr(c + '.' + a)[0]]
        start = values()
        tool.flip()
        self.assertNotEqual(values(), start)
        self.assertAlmostEqual(cmds.getAttr('l_arm001_CTRL.rotateZ'), 0)
        tool.flip()
        self.assertEqual(values(), start)

    def test_undo_selection_keys_and_problems(self):
        self.rig()
        cmds.setAttr('l_arm001_CTRL.rotateZ', 40)
        cmds.setAttr('l_arm002_CTRL.rotateZ', 20)
        cmds.setKeyframe('r_arm001_CTRL', attribute='rotateZ', time=1, value=0)
        cmds.setKeyframe('r_arm001_CTRL', attribute='rotateZ', time=9, value=0)
        cmds.currentTime(5)
        cmds.undoInfo(state=True)
        cmds.select('l_arm001_CTRL')
        tool.mirror('l')
        cmds.currentTime(9)
        cmds.currentTime(5)
        self.assertAlmostEqual(abs(cmds.getAttr('r_arm001_CTRL.rotateZ')), 40)
        self.assertEqual(cmds.getAttr('r_arm002_CTRL.rotateZ'), 0)
        cmds.setAttr('r_arm002_CTRL.rotateZ', lock=True)
        cmds.select('l_arm002_CTRL')
        self.assertEqual([checks.leaf(c) for c in
                          tool.mirror('l')['blocked']], ['r_arm002_CTRL'])
        cmds.rename('r_hand001_CTRL', 'r_hnd001_CTRL')
        cmds.select('l_hand001_CTRL')
        self.assertEqual([checks.leaf(c) for c in
                          tool.mirror('l')['no_partner']], ['l_hand001_CTRL'])

    def test_one_undo_restores_the_pose(self):
        self.rig()
        cmds.undoInfo(state=True)
        cmds.setAttr('l_arm001_CTRL.rotateZ', 40)
        tool.mirror('l')
        self.assertNotEqual(cmds.getAttr('r_arm001_CTRL.rotateZ'), 0)
        cmds.undo()
        self.assertEqual(cmds.getAttr('r_arm001_CTRL.rotateZ'), 0)
        self.assertAlmostEqual(cmds.getAttr('l_arm001_CTRL.rotateZ'), 40)


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ToolsTest)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if len(sys.argv) > 1:
        run.write_json(RESULTS, sys.argv[1])
    maya.standalone.uninitialize()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
