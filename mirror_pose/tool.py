# -*- coding: utf-8 -*-
"""Mirror a pose between the left and right controls of a rig.

    mirror('l')   left to right        flip()    swap both sides
    mirror('r')   right to left        reset()   back to default values

They act on the selected controls, or on every control if none is selected.
Controls are paired by name: l_arm_CTRL and r_arm_CTRL.

The rest pose is every control at zero. If a rig was not built that way, open
it in its neutral pose and call save_rest() first.
"""
from __future__ import absolute_import, division, print_function

import contextlib

import maya.api.OpenMaya as om2
import maya.cmds as cmds

from rigqa import checks

AXES = 'XYZ'
OTHER = {'l': 'r', 'r': 'l', 'x': 'x'}
ALIGNED = 0.9999
BASE = (('translate', 0.0), ('rotate', 0.0), ('scale', 1.0))
_rest = {}


class NeedsRestPose(ValueError):
    """The rig does not work with its controls at zero."""


@contextlib.contextmanager
def _one_undo():
    auto = cmds.autoKeyframe(query=True, state=True)
    cmds.undoInfo(openChunk=True, chunkName='mirrorPose')
    cmds.autoKeyframe(state=False)
    try:
        yield
    finally:
        cmds.autoKeyframe(state=auto)
        cmds.undoInfo(closeChunk=True)


def side(ctrl):
    name = checks.leaf(ctrl)
    return name[0] if name[:2] in ('l_', 'r_', 'x_') else ''


def _key(ctrl):
    return checks.namespace(ctrl), checks.leaf(ctrl)


def _pairs(ctrls):
    """Return {control: partner} and the controls without a partner."""
    index = dict((_key(c), c) for c in checks.controls())
    pairs, alone = {}, []
    for ctrl in ctrls:
        which = side(ctrl)
        space, name = _key(ctrl)
        partner = index.get((space, OTHER.get(which, '') + name[1:]))
        if partner:
            pairs[ctrl] = partner
        else:
            alone.append(ctrl)
    return pairs, sorted(alone)


def _targets(which=None):
    ctrls = checks.controls()
    selected = set(cmds.ls(selection=True, long=True) or [])
    chosen = [c for c in ctrls if c in selected]
    # Selecting either side of a pair is enough.
    chosen = sorted(set(chosen) | set(_pairs(chosen)[0].values())) or ctrls
    return [c for c in chosen if which is None or side(c) == which]


def _free(ctrl, attr):
    """True if a person can change the channel: not locked, not driven."""
    plug = ctrl + '.' + attr
    if cmds.getAttr(plug, lock=True):
        return False
    source = cmds.listConnections(plug, source=True, destination=False) or []
    return not source or cmds.objectType(source[0], isAType='animCurve')


def _set(ctrl, attr, value):
    plug = ctrl + '.' + attr
    cmds.setAttr(plug, value)
    if cmds.listConnections(plug, source=True, destination=False):
        cmds.setKeyframe(plug, value=value)


def _extra(ctrl):
    """Numeric attributes added by the rigger, such as an IK/FK switch."""
    return [a for a in cmds.listAttr(ctrl, userDefined=True, keyable=True,
                                     scalar=True) or []]


def _channels(ctrl):
    return [t + a for t in ('translate', 'rotate', 'scale') for a in AXES] + \
        _extra(ctrl)


def _frame(ctrl):
    """The axes the channels act on, and whether they are left-handed."""
    matrix = om2.MMatrix(cmds.getAttr(ctrl + '.parentMatrix[0]'))
    rows = [om2.MVector(*[matrix.getElement(r, c) for c in range(3)]).normal()
            for r in range(3)]
    turn = rows
    if cmds.nodeType(ctrl) == 'joint':
        orient = cmds.getAttr(ctrl + '.jointOrient')[0]
        euler = om2.MEulerRotation(*[om2.MAngle(v, om2.MAngle.kDegrees)
                                     .asRadians() for v in orient])
        matrix = euler.asMatrix() * matrix
        turn = [om2.MVector(*[matrix.getElement(r, c) for c in range(3)])
                .normal() for r in range(3)]
    return rows, turn, -1 if (rows[0] ^ rows[1]) * rows[2] < 0 else 1


def _signs(ctrl, partner, frames):
    """How each channel changes sign across the YZ plane.

    Returns None if the two controls are not oriented as a mirror image.
    """
    signs = {}
    move, turn, hand = frames[ctrl]
    other_move, other_turn, other_hand = frames[partner]
    for i, axis in enumerate(AXES):
        for attr, a, b, factor in (
                ('translate', move[i], other_move[i], 1),
                ('rotate', turn[i], other_turn[i], -hand * other_hand)):
            dot = om2.MVector(-a.x, a.y, a.z) * b
            if abs(dot) < ALIGNED:
                return None
            signs[attr + axis] = factor * (1 if dot > 0 else -1)
    return signs


def _scene():
    return cmds.file(query=True, sceneName=True)


def save_rest():
    """Use the current pose as the rest pose of the open scene."""
    _rest.clear()
    _rest['scene'] = _scene()
    for ctrl in checks.controls():
        _rest[ctrl] = dict((a, cmds.getAttr(ctrl + '.' + a)[0])
                           for a, _default in BASE)
    return len(_rest) - 1


def _rest_of(ctrl):
    if _rest.get('scene') == _scene() and ctrl in _rest:
        return _rest[ctrl]
    return dict((a, (v,) * 3) for a, v in BASE)


def _require_rest(ctrls):
    """A negative scale means that zero is not the rest pose of the rig."""
    for ctrl in ctrls:
        scale = cmds.getAttr(ctrl + '.scale')[0]
        if min(scale) < 0 and min(_rest_of(ctrl)['scale']) > 0:
            raise NeedsRestPose('Save the rest pose first: %s has a negative '
                                'scale' % checks.leaf(ctrl))


def _matrix(rows):
    return om2.MMatrix([[r.x, r.y, r.z, 0] for r in rows] + [[0, 0, 0, 1]])


def _euler(values, order):
    return om2.MEulerRotation(*[om2.MAngle(v, om2.MAngle.kDegrees).asRadians()
                                for v in values], order=order)


def _adapt(ctrl, partner, frames):
    """Mirror the motion since the rest pose, whatever the axes are."""
    flip_x = om2.MMatrix([[-1, 0, 0, 0], [0, 1, 0, 0],
                          [0, 0, 1, 0], [0, 0, 0, 1]])
    move, turn = [_matrix(f) for f in frames[ctrl][:2]]
    other_move, other_turn = [_matrix(f) for f in frames[partner][:2]]
    rest, other_rest = _rest_of(ctrl), _rest_of(partner)
    order = cmds.getAttr(ctrl + '.rotateOrder')
    other_order = cmds.getAttr(partner + '.rotateOrder')

    now = cmds.getAttr(ctrl + '.translate')[0]
    offset = om2.MVector(*[a - b for a, b in zip(now, rest['translate'])]) * (
        move * flip_x * other_move.inverse())
    values = dict(('translate' + a, v + o) for a, v, o in
                  zip(AXES, offset, other_rest['translate']))

    moved = _euler(rest['rotate'], order).asMatrix().inverse() * \
        _euler(cmds.getAttr(ctrl + '.rotate')[0], order).asMatrix()
    bridge = turn * flip_x * other_turn.inverse()
    turned = om2.MTransformationMatrix(
        _euler(other_rest['rotate'], other_order).asMatrix() *
        bridge.inverse() * moved * bridge).rotation()
    turned.reorderIt(other_order)
    turned = turned.closestSolution(_euler(other_rest['rotate'], other_order))
    values.update(('rotate' + a, om2.MAngle(v).asDegrees())
                  for a, v in zip(AXES, (turned.x, turned.y, turned.z)))
    values.update(('scale' + a, v / b * o) for a, v, b, o in zip(
        AXES, cmds.getAttr(ctrl + '.scale')[0], rest['scale'],
        other_rest['scale']))
    return values


def _measure(ctrls):
    """Read the axes with the whole rig at rest, then restore the pose."""
    spaces = set(checks.namespace(c) for c in ctrls)
    rig = [c for c in checks.controls() if checks.namespace(c) in spaces]
    saved = []
    for ctrl in rig:
        for attr, values in _rest_of(ctrl).items():
            for axis, value in zip(AXES, values):
                if _free(ctrl, attr + axis):
                    plug = ctrl + '.' + attr + axis
                    saved.append((plug, cmds.getAttr(plug)))
                    cmds.setAttr(plug, value)
    try:
        return dict((c, _frame(c)) for c in ctrls)
    finally:
        for plug, value in saved:
            cmds.setAttr(plug, value)


def _simple_rest(ctrl):
    return all(not checks.differs(_rest_of(ctrl)[a], v) for a, v in BASE)


def _apply(ctrls):
    """Copy each control, mirrored, to its partner."""
    pairs, alone = _pairs(ctrls)
    both = sorted(set(pairs) | set(pairs.values()))
    _require_rest(both)
    adapted, changes, done, blocked = [], [], [], []
    with _one_undo():
        frames = _measure(both)
        for ctrl, partner in sorted(pairs.items()):
            simple = _simple_rest(ctrl) and _simple_rest(partner) and \
                cmds.getAttr(ctrl + '.rotateOrder') == \
                cmds.getAttr(partner + '.rotateOrder')
            signs = _signs(ctrl, partner, frames) if simple else None
            values = {}
            if signs is None:
                adapted.append(ctrl)
                signs, values = {}, _adapt(ctrl, partner, frames)
            done.append(partner)
            for attr in _channels(ctrl):
                if not cmds.attributeQuery(attr, node=partner, exists=True):
                    continue
                value = cmds.getAttr(ctrl + '.' + attr) * signs.get(attr, 1)
                value = values.get(attr, value)
                if _free(partner, attr):
                    changes.append((partner, attr, value))
                elif abs(cmds.getAttr(partner + '.' + attr) - value) > 1e-3 \
                        and partner not in blocked:
                    blocked.append(partner)
        for change in changes:
            _set(*change)
    return {'done': done, 'no_partner': alone, 'adapted': adapted,
            'blocked': blocked}


def mirror(source='l'):
    return _apply(_targets(source))


def flip():
    """Swap both sides. A selected control brings its partner with it."""
    ctrls = [c for c in _targets() if side(c)]
    pairs, alone = _pairs(ctrls)
    result = _apply(sorted(set(pairs) | set(pairs.values())))
    result['no_partner'] = alone
    return result


def reset():
    selected = set(cmds.ls(selection=True, long=True) or [])
    done = [c for c in checks.controls() if c in selected] or \
        checks.controls()
    _require_rest(done)
    with _one_undo():
        for ctrl in done:
            values = dict((a + axis, v) for a, rest in _rest_of(ctrl).items()
                          for axis, v in zip(AXES, rest))
            for channel in _channels(ctrl):
                if _free(ctrl, channel):
                    _set(ctrl, channel, values[channel] if channel in values
                         else cmds.attributeQuery(channel, node=ctrl,
                                                  listDefault=True)[0])
    return {'done': done, 'no_partner': [], 'adapted': [], 'blocked': []}
