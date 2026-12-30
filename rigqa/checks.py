# -*- coding: utf-8 -*-
"""Read-only rig checks. Every check returns a list of findings.

Compatible with Python 2.7 (Maya 2016) and Python 3.7+ (newer Maya versions).
"""
from __future__ import absolute_import, division, print_function

import difflib
import glob
import io
import json
import os
import re

import maya.cmds as cmds

ERROR = 'error'
WARNING = 'warning'
TOLERANCE = 1e-4

NON_CONTROL_CURVES = ('CRV',)
PROFILES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'profiles')
DEFAULT_PROFILE = 'lab'
profile = {}


def profiles():
    return sorted(f[:-5] for f in os.listdir(PROFILES) if f.endswith('.json'))


def use_profile(name):
    """Load the studio rules (names, offset groups...) from profiles/."""
    with io.open(os.path.join(PROFILES, name + '.json'),
                 encoding='utf-8') as handle:
        rules = json.load(handle)
    profile.clear()
    profile.update(rules, name=name)


use_profile(DEFAULT_PROFILE)


def finding(code, severity, node, message):
    return {'code': code, 'severity': severity, 'node': node,
            'message': message}


def leaf(path):
    """Node name without DAG path or namespace."""
    return path.split('|')[-1].split(':')[-1]


def suffix(path):
    return leaf(path).rsplit('_', 1)[-1]


def differs(values, default):
    return any(abs(v - default) > TOLERANCE for v in values)


def joints():
    return sorted(cmds.ls(type='joint', long=True) or [])


def controls():
    """Transforms that own a NURBS curve, except construction curves."""
    shapes = cmds.ls(type='nurbsCurve', long=True, noIntermediate=True) or []
    owners = set()
    for shape in shapes:
        owners.update(cmds.listRelatives(shape, parent=True, fullPath=True) or [])
    return sorted(o for o in owners if suffix(o) not in NON_CONTROL_CURVES)


def check_empty():
    cameras = set(cmds.listRelatives(cmds.ls(type='camera', long=True),
                                     parent=True, fullPath=True) or [])
    if set(cmds.ls(type='transform', long=True) or []) - cameras:
        return []
    return [finding('EMPTY_SCENE', WARNING, '', 'Scene has no rig nodes.')]


def namespace(path):
    return path.split('|')[-1].rpartition(':')[0]


def _is_driven(node, attr, axis):
    """True if the channel is animated or connected, so its value is intended."""
    return any(cmds.listConnections('%s.%s%s' % (node, attr, a), source=True,
                                    destination=False) for a in ('', axis))


def check_control_zeroed():
    out = []
    for ctrl in controls():
        bad = []
        for attr, default in (('translate', 0), ('rotate', 0), ('scale', 1)):
            values = cmds.getAttr(ctrl + '.' + attr)[0]
            if any(differs([v], default) and not _is_driven(ctrl, attr, axis)
                   for v, axis in zip(values, 'XYZ')):
                bad.append(attr)
        if bad:
            out.append(finding('CTRL_NOT_ZEROED', WARNING, ctrl,
                               'Not at default: ' + ', '.join(bad)))
    return out


def check_control_offset():
    out = []
    for ctrl in controls():
        parent = cmds.listRelatives(ctrl, parent=True, fullPath=True) or []
        if not parent or not re.search(profile['offset_name'],
                                       leaf(parent[0])):
            out.append(finding('CTRL_NO_OFFSET', WARNING, ctrl,
                               'Parent is not an offset group (%s).'
                               % profile['offset_example']))
    return out


def check_joint_scale():
    out = []
    for joint in joints():
        scale = cmds.getAttr(joint + '.scale')[0]
        if differs(scale, 1):
            out.append(finding(
                'JOINT_SCALE', ERROR, joint,
                'Scale is (%s), expected 1.' % ', '.join('%g' % v for v in scale)))
    return out


def check_duplicate_names():
    # Maya returns a partial path ("a|b") only when the short name is ambiguous.
    clashing = [n for n in cmds.ls(type='transform', shortNames=True) or []
                if '|' in n]
    return [finding('DUPLICATE_NAME', ERROR, path, 'Short name is not unique.')
            for path in sorted(cmds.ls(clashing, long=True) or [])] \
        if clashing else []


def check_naming():
    out = []
    ctrls = controls()
    for expected, rule, nodes in (('JNT', 'joint_name', joints()),
                                  ('CTRL', 'control_name', ctrls)):
        for node in nodes:
            if not re.match(profile[rule], leaf(node)):
                out.append(finding(
                    'NAME_CONVENTION', WARNING, node, 'Expected %s_%s.'
                    % (profile['name_example'], expected)))
    return out


def check_side_names():
    """Left and right controls whose names almost match: likely a typo.

    A control with no similar partner is not reported: it can be intended.
    """
    out = []
    sides = {}
    for ctrl in controls():
        name = leaf(ctrl)
        if name[:2] in ('l_', 'r_'):
            sides.setdefault(namespace(ctrl), {'l_': {}, 'r_': {}})[
                name[:2]][name[2:]] = ctrl
    for pair in sides.values():
        left = sorted(set(pair['l_']) - set(pair['r_']))
        right = sorted(set(pair['r_']) - set(pair['l_']))
        for name in left:
            # Numbers must match: l_toe01 and r_toe02 are different controls.
            same = [r for r in right
                    if re.findall(r'\d+', r) == re.findall(r'\d+', name)]
            close = difflib.get_close_matches(name, same, 1, 0.9)
            if close:
                right.remove(close[0])
                out.append(finding('SIDE_NAME_MISMATCH', WARNING,
                                   pair['l_'][name], 'Its right side is named '
                                   'r_%s.' % close[0]))
    return out


def check_joint_hierarchy():
    """In each namespace, the skeleton with most joints is the main one.

    Without the single_skeleton rule, only joints left outside every group
    are reported.
    """
    all_joints = set(joints())
    trees = {}
    for joint in all_joints:
        parts = joint.split('|')
        ancestors = ['|'.join(parts[:i]) for i in range(2, len(parts) + 1)]
        root = next(a for a in ancestors if a in all_joints)
        trees[root] = trees.get(root, 0) + 1
    main = {}
    for root in sorted(trees, key=lambda r: (-trees[r], r)):
        main.setdefault(namespace(root), root)
    return [finding('JOINT_OUTSIDE_ROOT', ERROR, root,
                    'Not under main root %s.' % main[namespace(root)])
            for root in sorted(trees) if root != main[namespace(root)] and
            (profile['single_skeleton'] or root.count('|') == 1)]


def check_constraints():
    out = []
    for node in sorted(cmds.ls(type='constraint', long=True) or []):
        if not cmds.attributeQuery('target', node=node, exists=True):
            continue
        sources = cmds.listConnections(node + '.target', source=True,
                                       destination=False) or []
        sources = set(cmds.ls(sources, long=True) or []) if sources else set()
        if not sources - {node}:
            out.append(finding('CONSTRAINT_NO_SOURCE', ERROR, node,
                               'No driver object is connected.'))
    return out


def check_skins():
    """A skin that lost its mesh: joints move, the character does not."""
    out = []
    for skin in sorted(cmds.ls(type='skinCluster') or []):
        if cmds.skinCluster(skin, query=True, influence=True) and \
                not cmds.skinCluster(skin, query=True, geometry=True):
            out.append(finding('SKIN_NOT_WORKING', ERROR, skin,
                               'Its mesh does not follow the joints.'))
    return out


def newer_version():
    """The Maya version that saved the scene, if it is newer than this one."""
    saved = (cmds.fileInfo('version', query=True) or [''])[0]
    years = [re.search(r'20\d\d', v) for v in (saved, cmds.about(version=True))]
    if all(years) and years[0].group() > years[1].group():
        return years[0].group()
    return ''


def check_version():
    saved = newer_version()
    return [finding('NEWER_MAYA', WARNING, '', 'Saved with Maya %s. Data can '
                    'be lost in this version.' % saved)] if saved else []


def _file_exists(path):
    path = os.path.expandvars(path)
    if not os.path.isabs(path):
        path = cmds.workspace(expandName=path)
    if '<' in path:  # <UDIM>, <f>...
        return bool(glob.glob(re.sub(r'<[^>]+>', '*', path)))
    return os.path.isfile(path)


def check_missing_files():
    out = []
    for ref in sorted(cmds.ls(type='reference') or []):
        if ref.split(':')[-1] in ('sharedReferenceNode', '_UNKNOWN_REF_NODE_'):
            continue
        try:
            path = cmds.referenceQuery(ref, filename=True,
                                       withoutCopyNumber=True)
        except RuntimeError:
            out.append(finding('MISSING_REFERENCE', ERROR, ref,
                               'Reference node has no file.'))
            continue
        if not _file_exists(path):
            out.append(finding('MISSING_REFERENCE', ERROR, ref,
                               'File not found: ' + path))
    for node in sorted(cmds.ls(type='file') or []):
        path = cmds.getAttr(node + '.fileTextureName') or ''
        if path and not _file_exists(path):
            out.append(finding('MISSING_TEXTURE', ERROR, node,
                               'File not found: ' + path))
    return out


CHECKS = (check_empty, check_control_zeroed, check_control_offset,
          check_joint_scale, check_duplicate_names, check_naming,
          check_side_names,
          check_joint_hierarchy, check_constraints, check_skins,
          check_version, check_missing_files)


def run_all():
    out = []
    for check in CHECKS:
        out.extend(check())
    return out
