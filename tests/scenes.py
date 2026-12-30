# -*- coding: utf-8 -*-
"""Synthetic scenes. No production data is used."""
from __future__ import absolute_import, division, print_function

import io

import maya.cmds as cmds


def clean():
    cmds.file(new=True, force=True)
    cmds.group(empty=True, name='x_rig001_GRP')
    parent = 'x_rig001_GRP'
    for i, name in enumerate(('x_root001_JNT', 'x_spine001_JNT',
                              'x_spine002_JNT')):
        cmds.createNode('joint', name=name, parent=parent)
        cmds.setAttr(name + '.translateY', i)
        parent = name
    cmds.createNode('transform', name='x_spine001_OFF', parent='x_rig001_GRP')
    cmds.circle(name='x_spine001_CTRL', constructionHistory=False)
    cmds.parent('x_spine001_CTRL', 'x_spine001_OFF')
    cmds.parentConstraint('x_spine001_CTRL', 'x_spine001_JNT',
                          name='x_spine001_PAC', maintainOffset=True)


def not_zeroed():
    clean()
    cmds.setAttr('x_spine001_CTRL.translateX', 2)


def no_offset():
    clean()
    cmds.parent('x_spine001_CTRL', 'x_rig001_GRP')


def joint_scale():
    clean()
    cmds.setAttr('x_spine001_JNT.scaleX', -1)
    cmds.setAttr('x_spine002_JNT.scaleY', 2)


def bad_names():
    clean()
    cmds.createNode('transform', name='x_a001_GRP', parent='x_rig001_GRP')
    cmds.createNode('transform', name='x_b001_GRP', parent='x_rig001_GRP')
    for parent in ('x_a001_GRP', 'x_b001_GRP'):
        cmds.createNode('transform', name='x_dup001_GRP', parent=parent)
    cmds.createNode('joint', name='Joint1', parent='x_spine002_JNT')


def stray_joint():
    clean()
    cmds.createNode('joint', name='l_lost001_JNT', parent='x_rig001_GRP')


def orphan_constraint():
    clean()
    pairs = cmds.listConnections('x_spine001_PAC.target', source=True,
                                 destination=False, plugs=True,
                                 connections=True)
    for dst, src in zip(pairs[::2], pairs[1::2]):
        if not src.startswith('x_spine001_PAC'):
            cmds.disconnectAttr(src, dst)


def missing_texture():
    clean()
    node = cmds.shadingNode('file', asTexture=True, name='x_skin001_TEX')
    cmds.setAttr(node + '.fileTextureName', 'C:/missing/skin.png',
                 type='string')


def empty():
    cmds.file(new=True, force=True)


def namespaced():
    clean()
    cmds.namespace(add='hero')
    for node in cmds.ls('x_*', long=True)[::-1]:
        name = node.split('|')[-1]
        if cmds.objExists(name):
            cmds.rename(name, 'hero:' + name)


def heavy(count=2000):
    clean()
    for i in range(count):
        cmds.createNode('joint', name='l_load%s%03d_JNT' % (
            'abcdefgh'[i // 1000], i % 1000), parent='x_spine002_JNT')


def save(path):
    cmds.file(rename=path)
    cmds.file(save=True, type='mayaAscii', force=True)


def write_corrupt(path):
    with io.open(path, 'w', encoding='utf-8') as handle:
        handle.write(u'//Maya ASCII 2016 scene\nthis is (not a scene {{{\n')


# id, builder, exact expected (code, node leaf) pairs
SCENARIOS = (
    ('R01_clean', clean, []),
    ('R02_not_zeroed', not_zeroed, [('CTRL_NOT_ZEROED', 'x_spine001_CTRL')]),
    ('R03_no_offset', no_offset, [('CTRL_NO_OFFSET', 'x_spine001_CTRL')]),
    ('R04_joint_scale', joint_scale, [('JOINT_SCALE', 'x_spine001_JNT'),
                                      ('JOINT_SCALE', 'x_spine002_JNT')]),
    ('R05_names', bad_names, [('DUPLICATE_NAME', 'x_dup001_GRP'),
                              ('DUPLICATE_NAME', 'x_dup001_GRP'),
                              ('NAME_CONVENTION', 'Joint1')]),
    ('R06_stray_joint', stray_joint, [('JOINT_OUTSIDE_ROOT', 'l_lost001_JNT')]),
    ('R07_orphan_constraint', orphan_constraint,
     [('CONSTRAINT_NO_SOURCE', 'x_spine001_PAC')]),
    ('R08_missing_texture', missing_texture,
     [('MISSING_TEXTURE', 'x_skin001_TEX')]),
    ('R09_empty', empty, [('EMPTY_SCENE', '')]),
    ('R10_namespace', namespaced, []),
    ('R11_heavy_2000_joints', heavy, []),
)
