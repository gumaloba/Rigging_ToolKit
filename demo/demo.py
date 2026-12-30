# -*- coding: utf-8 -*-
"""Demo helpers.

From a terminal, `mayapy -m demo.demo` writes three scenes to .tmp/demo.
Inside Maya, setup() creates a rotated control to group with v1 or v2.
"""
from __future__ import absolute_import, division, print_function

import io
import os

import maya.cmds as cmds

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, '.tmp', 'demo').replace('\\', '/')
CTRL = 'l_arm001_CTRL'


def broken():
    """A rig with a flipped joint, an unzeroed control and a lost driver."""
    from tests import scenes
    scenes.orphan_constraint()
    cmds.setAttr('x_spine002_JNT.scaleX', -1)
    cmds.setAttr('x_spine001_CTRL.translateX', 2)


def write_scenes():
    from tests import scenes
    if not os.path.isdir(FOLDER):
        os.makedirs(FOLDER)
    for name, builder in (('clean', scenes.clean), ('broken', broken)):
        builder()
        scenes.save('%s/%s.ma' % (FOLDER, name))
    with io.open(FOLDER + '/corrupt.ma', 'w', encoding='utf-8') as handle:
        handle.write(u'//Maya ASCII 2020 scene\nthis is (not a scene {{{\n')


def setup():
    """New scene: a rotated control, and a red copy that marks its place."""
    cmds.file(new=True, force=True)
    points = [(0, 0, 0), (4, 0, 0), (4, 1, 0), (0, 1, 0), (0, 0, 0)]
    for name, color in (('x_reference001_CRV', 13), (CTRL, 17)):
        node = cmds.curve(degree=1, point=points, name=name)
        shape = cmds.listRelatives(node, shapes=True, fullPath=True)[0]
        cmds.setAttr(shape + '.overrideEnabled', True)
        cmds.setAttr(shape + '.overrideColor', color)
        cmds.setAttr(node + '.translate', 1, 2, 0)
        cmds.setAttr(node + '.rotate', 0, 0, 45)
    cmds.select(CTRL)


def run(version):
    """Group the control and say whether it moved."""
    import importlib
    tool = importlib.import_module('create_group.' + version)
    before = cmds.xform(CTRL, query=True, worldSpace=True, matrix=True)
    tool.create([CTRL])
    after = cmds.xform(CTRL, query=True, worldSpace=True, matrix=True)
    moved = any(abs(a - b) > 1e-4 for a, b in zip(before, after))
    cmds.select(CTRL)
    print('%s: %s' % (version, 'CONTROL MOVED' if moved else 'ok'))
    return moved


if __name__ == '__main__':
    import maya.standalone
    maya.standalone.initialize(name='python')
    write_scenes()
    print('Scenes written to ' + FOLDER)
    maya.standalone.uninitialize()
