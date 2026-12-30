# -*- coding: utf-8 -*-
"""Find leftovers of other projects in a rig and remove them in a copy.

    result = clean_copy('rig.ma', 'rig_clean.ma')

The original file is never written. The copy is reopened and compared with
the original at rest and with every control moved.
"""
from __future__ import absolute_import, division, print_function

import os

import maya.api.OpenMaya as om2
import maya.cmds as cmds

from rigqa import checks, run

LABELS = (('unknown', 'Unknown nodes'),
          ('plugins', 'Missing plug-ins'),
          ('scripts', 'Embedded scripts'),
          ('shading', 'Unused materials and textures'),
          ('namespaces', 'Empty namespaces'))
# Scripts can belong to the rig, so a person has to choose them.
DEFAULT = ('unknown', 'plugins', 'shading', 'namespaces')
MAYA_SCRIPTS = ('uiConfigurationScriptNode', 'sceneConfigurationScriptNode')
DEFAULT_SHADING = ('initialShadingGroup', 'initialParticleSE')
HELPERS = ('place2dTexture', 'place3dTexture', 'bump2d', 'bump3d',
           'materialInfo', 'shadingEngine', 'defaultShaderList',
           'defaultTextureList', 'defaultRenderUtilityList', 'partition',
           'nodeGraphEditorInfo', 'colorManagementGlobals')
TOLERANCE = 1e-3


def _own(nodes):
    """Leave out nodes of referenced files and Maya's default nodes."""
    default = set(cmds.ls(defaultNodes=True) or [])
    return [n for n in nodes if n not in default
            and not cmds.referenceQuery(n, isNodeReferenced=True)]


def _unknown():
    """Nodes of plug-ins that are not installed.

    Without the UI, Maya also calls some of its own nodes unknown. Those have
    no plug-in name and are left alone.
    """
    nodes = cmds.ls(type=('unknown', 'unknownDag', 'unknownTransform')) or []
    return sorted(_own([n for n in nodes
                        if cmds.unknownNode(n, query=True, plugin=True)]))


def _unused_shading():
    used = set(DEFAULT_SHADING)
    groups = cmds.ls(type='shadingEngine') or []
    for group in groups:
        if cmds.sets(group, query=True) or \
                cmds.referenceQuery(group, isNodeReferenced=True):
            used.add(group)
            used.update(cmds.listHistory(group, pruneDagObjects=True) or [])
    shading = set((cmds.ls(materials=True) or []) + groups +
                  (cmds.ls(textures=True) or []) +
                  (cmds.ls(type=HELPERS[:4]) or []))
    out = []
    for node in sorted(shading - used):
        # Something else (a deformer, a light...) may read a texture.
        readers = cmds.listHistory(node, future=True, allFuture=True) or []
        if all(r in shading and r not in used or cmds.nodeType(r) in HELPERS
               for r in readers):
            out.append(node)
    return _own(out)


def _empty_namespaces():
    cmds.namespace(setNamespace=':')
    out = []
    for name in cmds.namespaceInfo(listOnlyNamespaces=True, recurse=True) or []:
        if name not in ('UI', 'shared') and not cmds.namespaceInfo(
                name, listOnlyDependencyNodes=True, recurse=True):
            out.append(name)
    return sorted(out, key=lambda n: -n.count(':'))


def scan():
    """Return {category: [names]} for the open scene."""
    return {
        'unknown': _unknown(),
        'plugins': sorted(cmds.unknownPlugin(query=True, list=True) or []),
        'scripts': sorted(n for n in _own(cmds.ls(type='script') or [])
                          if n not in MAYA_SCRIPTS),
        'shading': _unused_shading(),
        'namespaces': _empty_namespaces()}


def remove(categories=DEFAULT):
    """Delete the leftovers of the open scene. Prefer clean_copy()."""
    for key in ('unknown', 'scripts', 'shading'):
        if key not in categories:
            continue
        for node in scan()[key]:
            if cmds.objExists(node):
                cmds.lockNode(node, lock=False)
                cmds.delete(node)
    if 'plugins' in categories:
        for name in scan()['plugins']:
            try:
                cmds.unknownPlugin(name, remove=True)
            except RuntimeError:  # still used by an unknown node
                pass
    if 'namespaces' in categories:
        for name in _empty_namespaces():
            cmds.namespace(removeNamespace=name)


def _snapshot():
    """World position of everything the animator sees or moves."""
    data = {}
    for node in checks.joints() + checks.controls():
        data[node] = cmds.xform(node, query=True, worldSpace=True, matrix=True)
    for mesh in cmds.ls(type='mesh', noIntermediate=True, long=True) or []:
        path = om2.MGlobal.getSelectionListByName(mesh).getDagPath(0)
        points = om2.MFnMesh(path).getPoints(om2.MSpace.kWorld)
        data[mesh] = [v for p in points for v in (p.x, p.y, p.z)]
    return data


def _pose():
    """Move every free control a little."""
    for index, ctrl in enumerate(checks.controls()):
        for attr, step in (('translateY', .2), ('rotateX', 8), ('rotateZ', 5)):
            plug = ctrl + '.' + attr
            if cmds.getAttr(plug, settable=True):
                cmds.setAttr(plug, cmds.getAttr(plug)
                             + step * (-1 if index % 2 else 1))


def signature():
    """The open rig at rest and posed. Leaves the scene posed."""
    rest = _snapshot()
    _pose()
    return rest, _snapshot()


def differences(before, after):
    """Names of the nodes that are missing or not in the same place."""
    out = set()
    for old, new in zip(before, after):
        for node in set(old) | set(new):
            a, b = old.get(node), new.get(node)
            if a is None or b is None or len(a) != len(b) or any(
                    not abs(x - y) <= TOLERANCE for x, y in zip(a, b)):
                out.add(node)
    return sorted(out)


def clean_copy(source, target, categories=DEFAULT):
    """Write a clean copy and prove that the rig still works the same.

    Leaves the copy open.
    """
    source, target = (os.path.abspath(p).replace('\\', '/')
                      for p in (source, target))
    if os.path.exists(target):
        raise ValueError('The copy already exists: ' + target)
    if not os.path.isfile(source):
        raise ValueError('File not found: ' + source)
    digest = run.sha256(source)
    run._open(source)
    if checks.check_empty():
        raise ValueError('Maya could not read the scene.')
    if checks.newer_version():
        raise ValueError('Saved with Maya %s: clean it there, or data can be '
                         'lost.' % checks.newer_version())
    before = scan()
    expected = signature()

    run._open(source)
    remove(categories)
    cmds.file(rename=target)
    cmds.file(save=True, force=True, type='mayaBinary'
              if target.lower().endswith('.mb') else 'mayaAscii')

    run._open(target)
    after = scan()
    changed = differences(expected, signature())
    run._open(target)
    return {'before': dict((k, len(v)) for k, v in before.items()),
            'after': dict((k, len(v)) for k, v in after.items()),
            'size_before': os.path.getsize(source),
            'size_after': os.path.getsize(target),
            'joints': len(checks.joints()), 'controls': len(checks.controls()),
            'changed': changed,
            'source_unchanged': run.sha256(source) == digest}
