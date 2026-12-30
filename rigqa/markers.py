# -*- coding: utf-8 -*-
"""Labels in the 3D view that point at each problem.

They are temporary: Maya never writes them to the file, and the scene is not
left as modified.
"""
from __future__ import absolute_import, division, print_function

import contextlib

import maya.cmds as cmds
import maya.OpenMaya as om

GROUP = 'rigQaMarkers'
MAX_BALLS = 100
RED, YELLOW = 13, 17
TITLES = {
    'CTRL_NOT_ZEROED': 'Control left posed',
    'CTRL_NO_OFFSET': 'No offset group',
    'JOINT_SCALE': 'Wrong joint scale',
    'DUPLICATE_NAME': 'Duplicate name',
    'NAME_CONVENTION': 'Wrong name',
    'SIDE_NAME_MISMATCH': 'Left/right names differ',
    'JOINT_OUTSIDE_ROOT': 'Stray joint',
    'CONSTRAINT_NO_SOURCE': 'Constraint without driver',
    'SKIN_NOT_WORKING': 'Skin not working',
    'NEWER_MAYA': 'Newer Maya version',
    'MISSING_TEXTURE': 'Missing texture',
    'MISSING_REFERENCE': 'Missing file',
    'EMPTY_SCENE': 'Empty scene',
}


@contextlib.contextmanager
def untouched():
    """Keep the selection, the undo queue and the "modified" flag."""
    modified = cmds.file(query=True, modified=True)
    selection = cmds.ls(selection=True, long=True) or []
    undo = cmds.undoInfo(query=True, state=True)
    cmds.undoInfo(stateWithoutFlush=False)
    try:
        yield
    finally:
        selection = [n for n in selection if cmds.objExists(n)]
        cmds.select(selection) if selection else cmds.select(clear=True)
        cmds.undoInfo(stateWithoutFlush=undo)
        cmds.file(modified=modified)


def _center(node):
    box = cmds.exactWorldBoundingBox(node)
    return [(box[i] + box[i + 3]) / 2 for i in range(3)]


def _size(node):
    box = cmds.exactWorldBoundingBox(node)
    return round(sum(box[i + 3] - box[i] for i in range(3)), 3)


def position(node):
    """Where the problem is in the scene, or None."""
    if not node or not cmds.objExists(node):
        return None
    if cmds.objectType(node, isAType='constraint'):
        node = cmds.listRelatives(node, parent=True, fullPath=True)[0]
    if cmds.objectType(node, isAType='transform'):
        return cmds.xform(node, query=True, worldSpace=True, rotatePivot=True)
    if cmds.nodeType(node) == 'skinCluster':
        meshes = cmds.ls(cmds.listHistory(node, future=True) or [],
                         type='mesh', noIntermediate=True)
        return _center(meshes[0]) if meshes else None
    if cmds.nodeType(node) == 'file':
        history = cmds.listHistory(node, future=True, pruneDagObjects=True)
        members = []
        for group in cmds.ls(history or [], type='shadingEngine'):
            members += cmds.sets(group, query=True) or []
        if members:
            return _center(max(sorted(members), key=_size))
    return None


def _temporary(node):
    selection = om.MSelectionList()
    selection.add(node)
    obj = om.MObject()
    selection.getDependNode(0, obj)
    om.MFnDependencyNode(obj).setDoNotWrite(True)
    return node


def _color(shape, color):
    cmds.setAttr(shape + '.overrideEnabled', True)
    cmds.setAttr(shape + '.overrideColor', color)


def _basis(camera):
    """Right and up directions of the camera."""
    if not camera:
        return (1, 0, 0), (0, 1, 0)
    matrix = cmds.xform(camera, query=True, worldSpace=True, matrix=True)
    return matrix[0:3], matrix[4:7]


def _dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def clear():
    if cmds.objExists(GROUP):
        with untouched():
            cmds.delete(GROUP)


def show(found, camera=None):
    """Mark the problems that have a place in the scene.

    Every spot gets a ball. Each kind of problem gets one label, with the
    number of cases. Returns the texts.
    """
    clear()
    spots, kinds = {}, {}
    for item in found:
        point = position(item['node'])
        if point is None:
            continue
        key = tuple(round(v, 3) for v in point)
        spots.setdefault(key, item['severity'])
        first, severity, count = kinds.get(item['code'],
                                           (key, item['severity'], 0))
        kinds[item['code']] = (first, severity, count + 1)
    if not kinds:
        return []
    notes = {}
    for code in sorted(kinds, key=lambda c: (kinds[c][1], c)):
        key, severity, count = kinds[code]
        text = TITLES.get(code, code) + (' (%d)' % count if count > 1 else '')
        notes.setdefault(key, [severity, []])[1].append(text)

    meshes = cmds.ls(type='mesh', noIntermediate=True, long=True) or []
    points = [p for m in meshes for p in _corners(m)] + list(spots)
    right, up = _basis(camera)
    across = [_dot(p, right) for p in points]
    height = [_dot(p, up) for p in points]
    middle = (min(across) + max(across)) / 2
    size = max(max(across) - min(across), max(height) - min(height)) or 1
    columns = {-1: [], 1: []}
    for key in notes:
        columns[-1 if _dot(key, right) < middle else 1].append(key)

    with untouched():
        _temporary(cmds.group(empty=True, world=True, name=GROUP))
        balls = dict((key, _ball(key, size * .018, spots[key]))
                     for key in sorted(spots)[:MAX_BALLS] + sorted(notes))
        for side, keys in columns.items():
            edge = (max(across) if side > 0 else min(across)) + side * size * .3
            last = None
            for key in sorted(keys, key=lambda k: -_dot(k, up)):
                level = _dot(key, up)
                if last is not None:
                    level = min(level, last - size * .07)
                last = level
                target = [p + r * (edge - _dot(key, right))
                          + u * (level - _dot(key, up))
                          for p, r, u in zip(key, right, up)]
                _label(balls[key], target, ' + '.join(notes[key][1]),
                       notes[key][0])
    return sorted(t for _severity, texts in notes.values() for t in texts)


def _corners(mesh):
    box = cmds.exactWorldBoundingBox(mesh)
    return [(x, y, z) for x in box[::3] for y in box[1::3] for z in box[2::3]]


def _ball(point, radius, severity):
    ball = _temporary(cmds.createNode('transform', parent=GROUP,
                                      name='rigQaSpot#'))
    shape = _temporary(cmds.createNode('implicitSphere', parent=ball))
    cmds.setAttr(shape + '.radius', radius)
    _color(shape, RED if severity == 'error' else YELLOW)
    cmds.setAttr(ball + '.translate', *point)
    return ball


def _label(ball, target, text, severity):
    shape = _temporary(cmds.annotate(ball, text=text, point=target))
    note = cmds.listRelatives(shape, parent=True, fullPath=True)[0]
    note = _temporary(cmds.rename(note, 'rigQaLabel#'))
    note = cmds.parent(note, GROUP)[0]
    _color(cmds.listRelatives(note, shapes=True, fullPath=True)[0],
           RED if severity == 'error' else YELLOW)
