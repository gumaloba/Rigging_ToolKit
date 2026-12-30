# -*- coding: utf-8 -*-
"""Behaviour every version of Create Group must keep.

Each case builds its own scene, calls create() and asserts the result.
"""
from __future__ import absolute_import, division, print_function

import maya.cmds as cmds

CTRL = 'l_arm001_CTRL'
OFF = 'l_arm001_OFF'


def control(name=CTRL, parent=None, t=(0, 0, 0), r=(0, 0, 0), s=(1, 1, 1)):
    kwargs = {'parent': parent} if parent else {}
    node = cmds.createNode('transform', name=name, **kwargs)
    node = ('%s|%s' % (parent, node.split('|')[-1])) if parent else '|' + node
    for attr, value in (('translate', t), ('rotate', r), ('scale', s)):
        cmds.setAttr(node + '.' + attr, *value)
    return node


def world(node):
    return cmds.xform(node, query=True, worldSpace=True, matrix=True)


def snapshot():
    """Every transform with its world matrix."""
    return {n: [round(v, 4) for v in world(n)]
            for n in cmds.ls(type='transform', long=True)}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def check_same(before, after, what):
    check(all(abs(a - b) < 1e-4 for a, b in zip(before, after)),
          '%s moved in world space' % what)


def check_zeroed(node):
    values = [v for a in ('translate', 'rotate', 'scale')
              for v in cmds.getAttr(node + '.' + a)[0]]
    check(all(abs(v - d) < 1e-6
              for v, d in zip(values, [0] * 6 + [1] * 3)),
          'control is not zeroed')


def check_rejected(create, nodes):
    before = snapshot()
    try:
        create(nodes)
    except ValueError:
        pass
    else:
        raise AssertionError('invalid input was accepted')
    check(snapshot() == before, 'scene changed after a rejected call')


def T01_translated(create):
    before = world(control(t=(1, 2, 3)))
    check(create([CTRL]) == ['|' + OFF], 'wrong group returned')
    check_same(before, world(CTRL), 'control')
    check_zeroed(CTRL)


def T02_rotated(create):
    before = world(control(t=(1, 2, 3), r=(30, 45, 60)))
    create([CTRL])
    check_same(before, world(CTRL), 'control')
    check_zeroed(CTRL)


def T03_keeps_parent(create):
    top = control('x_top001_GRP', t=(5, 0, 0), r=(0, 90, 0))
    before = world(control(parent=top, t=(1, 0, 0)))
    check(create([CTRL]) == [top + '|' + OFF], 'group left its parent')
    check_same(before, world(CTRL), 'control')


def T04_keeps_children(create):
    ctrl = control(t=(1, 2, 3), s=(2, 2, 2))
    before = world(control('l_hand001_CTRL', parent=ctrl, t=(4, 0, 0)))
    create([CTRL])
    check(cmds.listRelatives(CTRL, children=True) == ['l_hand001_CTRL'],
          'child was lost')
    check_same(before, world('l_hand001_CTRL'), 'child')


def T05_duplicate_names(create):
    a, b = control('x_a001_GRP'), control('x_b001_GRP')
    control(parent=a)
    target = control(parent=b)
    check(create([target]) == [b + '|' + OFF], 'wrong control was grouped')
    check(cmds.objExists(a + '|' + CTRL), 'the other control changed')


def T06_namespace(create):
    cmds.namespace(add='hero')
    control('hero:' + CTRL)
    check(create(['hero:' + CTRL]) == ['|hero:' + OFF],
          'group is outside the namespace')


def T07_nested_batch(create):
    parent = control(t=(1, 0, 0))
    before = world(control('l_hand001_CTRL', parent=parent, t=(0, 2, 0)))
    groups = create([CTRL, 'l_hand001_CTRL'])
    check([g.split('|')[-1] for g in groups] == [OFF, 'l_hand001_OFF'],
          'wrong groups or order')
    check(all(cmds.objExists(g) for g in groups), 'returned path is stale')
    check_same(before, world('l_hand001_CTRL'), 'child control')


def T08_single_undo(create):
    control(t=(1, 2, 3))
    before = snapshot()
    cmds.undoInfo(state=True, infinity=True)
    cmds.flushUndo()
    create([CTRL])
    cmds.undo()
    check(snapshot() == before, 'one undo does not restore the scene')


def T09_missing_node(create):
    check_rejected(create, ['l_nope001_CTRL'])


def T10_batch_is_atomic(create):
    control(t=(1, 2, 3))
    check_rejected(create, [CTRL, 'l_nope001_CTRL'])


def T11_locked_channel(create):
    control(t=(1, 2, 3))
    cmds.setAttr(CTRL + '.translateX', lock=True)
    check_rejected(create, [CTRL])


def T12_name_collision(create):
    control()
    control(OFF)
    check_rejected(create, [CTRL])


def T13_run_twice(create):
    control(t=(1, 2, 3))
    first = create([CTRL])
    before = snapshot()
    check(create([CTRL]) == first, 'second run returned another group')
    check(snapshot() == before, 'second run changed the scene')


def T14_500_controls(create):
    nodes = [control('l_load%03d_CTRL' % i, t=(i, 0, 0)) for i in range(500)]
    check(len(set(create(nodes))) == 500, 'some groups are missing')


CASES = [(name, func) for name, func in sorted(globals().items())
         if name[0] == 'T' and name[1:3].isdigit()]
