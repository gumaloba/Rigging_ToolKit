# -*- coding: utf-8 -*-
"""Run AI-proposed cases. A case is data; nothing in it is executed as code."""
from __future__ import absolute_import, division, print_function

import maya.cmds as cmds

from toolreg.cases import check, check_rejected, check_same, check_zeroed, world


def build(setup):
    for node in setup:
        kwargs = {'parent': node['parent']} if 'parent' in node else {}
        name = cmds.createNode('transform', name=node['name'], **kwargs)
        cmds.setAttr(name + '.rotateOrder', node.get('rotateOrder', 0))
        for attr in ('translate', 'rotate', 'scale', 'rotateAxis'):
            if attr in node:
                cmds.setAttr(name + '.' + attr, *node[attr])
        if 'movePivotTo' in node:
            cmds.xform(name, objectSpace=True, preserve=True,
                       pivots=node['movePivotTo'])


def as_function(case):
    """Turn a case into a function that toolreg.run.run_case can call."""
    def func(create):
        build(case['setup'])
        if case['expect'] == 'rejected':
            check_rejected(create, case['call'])
            return
        names = [node['name'] for node in case['setup']]
        before = {name: world(name) for name in names}
        groups = create(case['call'])
        check(len(groups) == len(case['call']), 'wrong number of groups')
        for name in names:
            check_same(before[name], world(name), name)
        for name in case['call']:
            check_zeroed(name)
    return func
