# -*- coding: utf-8 -*-
"""Create Group v1: put a zeroed offset group above each control.

The control keeps its world position and ends with default channels.
Input is validated first, so a bad node never leaves the scene half changed.
"""
from __future__ import absolute_import, division, print_function

import maya.api.OpenMaya as om
import maya.cmds as cmds

VERSION = '1.1'
CHANNELS = [a + x for a in ('translate', 'rotate', 'scale') for x in 'XYZ'] + \
    ['shearXY', 'shearXZ', 'shearYZ']
# Part of the local matrix but not shown as channels. The group already carries
# their effect, so leaving them on the control would apply it twice.
HIDDEN = [a + x for a in ('rotateAxis', 'rotatePivotTranslate',
                          'scalePivotTranslate') for x in 'XYZ']


def group_name(path, suffix='OFF'):
    """hero:l_arm001_CTRL -> hero:l_arm001_OFF"""
    return path.split('|')[-1].rsplit('_', 1)[0] + '_' + suffix


def parent_of(path):
    return (cmds.listRelatives(path, parent=True, fullPath=True) or [None])[0]


def has_group(path, suffix='OFF'):
    parent = parent_of(path)
    return bool(parent) and parent.split('|')[-1] == group_name(path, suffix)


def validate(node, suffix='OFF'):
    """Return the full path, or raise ValueError."""
    paths = cmds.ls(node, long=True) or []
    if len(paths) != 1:
        raise ValueError('%s: expected one node, found %d' % (node, len(paths)))
    path = paths[0]
    if cmds.nodeType(path) != 'transform':
        raise ValueError('%s: not a transform' % node)
    if has_group(path, suffix):
        return path
    for channel in CHANNELS + HIDDEN:
        if not cmds.getAttr(path + '.' + channel, settable=True):
            raise ValueError('%s: %s is locked or connected' % (node, channel))
    sibling = '%s|%s' % (parent_of(path) or '', group_name(path, suffix))
    if cmds.objExists(sibling):
        raise ValueError('%s: %s already exists' % (node, sibling))
    return path


def create(nodes):
    """Return the full path of each control's offset group, in input order."""
    paths = [validate(node) for node in nodes]
    # DAG handles stay valid when a parent in the same batch is regrouped.
    handles = [om.MSelectionList().add(p).getDagPath(0) for p in paths]
    groups = []
    cmds.undoInfo(openChunk=True, chunkName='createGroup')
    try:
        for handle in handles:
            path = handle.fullPathName()
            if not has_group(path):
                _insert(path)
            groups.append(om.MDagPath(handle).pop())
    finally:
        cmds.undoInfo(closeChunk=True)
    return [g.fullPathName() for g in groups]


def _insert(path):
    parent = parent_of(path)
    matrix = cmds.getAttr(path + '.matrix')
    kwargs = {'parent': parent} if parent else {}
    group = cmds.createNode('transform', name=group_name(path),
                            skipSelect=True, **kwargs)
    group = cmds.ls(group, long=True)[0] if parent is None else \
        parent + '|' + group.split('|')[-1]
    cmds.setAttr(group + '.rotateOrder', cmds.getAttr(path + '.rotateOrder'))
    cmds.xform(group, matrix=matrix, objectSpace=True)
    child = cmds.parent(path, group, relative=True)[0]
    child = group + '|' + child.split('|')[-1]
    for channel in CHANNELS:
        cmds.setAttr(child + '.' + channel, 1 if 'scale' in channel else 0)
    for channel in HIDDEN:
        cmds.setAttr(child + '.' + channel, 0)
