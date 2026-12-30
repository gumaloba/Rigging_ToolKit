# -*- coding: utf-8 -*-
"""Create Group v2: adds a `suffix` option.

WARNING: this version contains DEFECTS PLANTED ON PURPOSE. It exists to show
that the regression suite finds them. Do not use it in production.
"""
from __future__ import absolute_import, division, print_function

import maya.cmds as cmds

from create_group.v1 import (CHANNELS, group_name, has_group, parent_of,
                             validate)

VERSION = '2.0'

# defect -> (what was broken, the only case expected to catch it)
PLANTED_DEFECTS = {
    'D1': ('Rotation is not copied to the group', 'T02_rotated'),
    'D2': ('Nodes are handled by short name', 'T05_duplicate_names'),
    'D3': ('Undo chunk was removed', 'T08_single_undo'),
    'D4': ('Validation runs inside the loop', 'T10_batch_is_atomic'),
}


def create(nodes, suffix='OFF'):
    groups = []
    for node in nodes:
        name = node.split('|')[-1]                                    # D2
        path = validate(name, suffix)                                 # D4
        if not has_group(path, suffix):                               # D3
            _insert(path, suffix)
        groups.append(parent_of(cmds.ls(name, long=True)[0]))
    return [cmds.ls(g.split('|')[-1], long=True)[0] for g in groups]


def _insert(path, suffix):
    parent = parent_of(path)
    kwargs = {'parent': parent} if parent else {}
    group = cmds.createNode('transform', name=group_name(path, suffix),
                            skipSelect=True, **kwargs)
    group = (parent or '') + '|' + group.split('|')[-1]
    for attr in ('translate', 'scale'):                               # D1
        cmds.setAttr(group + '.' + attr, *cmds.getAttr(path + '.' + attr)[0])
    child = cmds.parent(path, group, relative=True)[0]
    child = group + '|' + child.split('|')[-1]
    for channel in CHANNELS:
        cmds.setAttr(child + '.' + channel, 1 if 'scale' in channel else 0)
