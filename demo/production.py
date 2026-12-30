# -*- coding: utf-8 -*-
"""A synthetic but production-like case: character rig, props and a shot.

`mayapy -m demo.production` writes to .tmp/production:

    hero_rig_v001.ma            rig delivered with typical mistakes
    hero_rig_v002.ma            the same rig, corrected
    hero_rig_dirty_v001.ma      the correct rig with leftovers of an old project
    crate_prop_v001.ma          prop
    seq010_sh020_anim_v001.ma   animated shot with a missing prop
    seq010_sh020_anim_v002.ma   the same shot, corrected
"""
from __future__ import absolute_import, division, print_function

import io
import math
import os
import struct
import zlib

import maya.cmds as cmds

from create_group import v1

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, '.tmp', 'production').replace('\\', '/')
WEAPON = 'r_weapon001_CTRL'

SPINE = (('x_root001', (0, 10, 0)), ('x_spine001', (0, 11, 0)),
         ('x_spine002', (0, 12.5, 0)), ('x_spine003', (0, 14, 0)),
         ('x_neck001', (0, 15.6, 0)), ('x_head001', (0, 16.4, 0)))
ARM = (('clavicle001', (0.5, 15, 0)), ('arm001', (1.9, 15, 0)),
       ('arm002', (3.7, 12.9, -0.2)), ('hand001', (5.3, 10.9, 0.1)))
LEG = (('leg001', (1, 9.6, 0)), ('leg002', (1.1, 5.2, 0.3)),
       ('foot001', (1.1, 1, 0)), ('toe001', (1.1, 0.3, 1.6)))
YELLOW, RED, BLUE = 17, 13, 6


def side_chain(side, chain):
    sign = 1 if side == 'l' else -1
    return [(side + '_' + n, (p[0] * sign, p[1], p[2])) for n, p in chain]


def _joints(chain, parent):
    for name, position in chain:
        parent = cmds.createNode('joint', name=name + '_JNT', parent=parent)
        cmds.xform(parent, worldSpace=True, translation=position)
        cmds.setAttr(parent + '.radius', 0.4)


def _control(name, position, parent, radius=1.0, normal=(0, 1, 0), color=YELLOW):
    ctrl = cmds.circle(name=name + '_CTRL', radius=radius, normal=normal,
                       constructionHistory=False)[0]
    shape = cmds.listRelatives(ctrl, shapes=True)[0]
    cmds.setAttr(shape + '.overrideEnabled', True)
    cmds.setAttr(shape + '.overrideColor', color)
    ctrl = cmds.parent(ctrl, parent)[0]
    cmds.xform(ctrl, worldSpace=True, translation=position)
    v1.create([ctrl])
    return ctrl


def _material(name, color):
    shader = cmds.shadingNode('lambert', asShader=True, name=name + '_MAT')
    group = cmds.sets(renderable=True, noSurfaceShader=True, empty=True,
                      name=name + '_SG')
    cmds.connectAttr(shader + '.outColor', group + '.surfaceShader')
    cmds.setAttr(shader + '.color', *color)
    return group


def _bind(mesh, joints, material, parent):
    cmds.sets(mesh, forceElement=material)
    cmds.parent(mesh, parent)
    cmds.skinCluster(joints, mesh, toSelectedBones=True, maximumInfluences=2)


def _tube(name, start, end, radius, joints, material, parent):
    axis = [b - a for a, b in zip(start, end)]
    mesh = cmds.polyCylinder(name=name + '_GEO', radius=radius, axis=axis,
                             height=math.sqrt(sum(v * v for v in axis)),
                             subdivisionsX=16, subdivisionsY=6,
                             constructionHistory=False)[0]
    cmds.setAttr(mesh + '.translate', *[(a + b) / 2
                                        for a, b in zip(start, end)])
    _bind(mesh, joints, material, parent)


def _ball(name, position, size, joint, material, parent):
    mesh = cmds.polySphere(name=name + '_GEO', radius=1, subdivisionsX=18,
                           subdivisionsY=12, constructionHistory=False)[0]
    cmds.setAttr(mesh + '.translate', *position)
    cmds.setAttr(mesh + '.scale', *size)
    _bind(mesh, [joint], material, parent)


def _write_texture(path, size=64):
    """A small striped PNG, so the rig has a real texture file."""
    rows = b''.join(
        b'\0' + bytes(bytearray((40, 70, 130) if y // 8 % 2 else (70, 110, 180)))
        * size for y in range(size))

    def chunk(kind, data):
        body = kind + data
        return struct.pack('>I', len(data)) + body + \
            struct.pack('>I', zlib.crc32(body) & 0xffffffff)
    with io.open(path, 'wb') as handle:
        handle.write(b'\x89PNG\r\n\x1a\n' + chunk(
            b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def build_rig():
    """Biped with FK spine and arms, IK legs, skinned meshes and a texture."""
    cmds.file(new=True, force=True)
    cmds.group(empty=True, name='x_hero001_GRP')
    for name in ('skeleton', 'controls', 'geometry', 'ik'):
        cmds.group(empty=True, name='x_%s001_GRP' % name,
                   parent='x_hero001_GRP')
    skeleton, geometry = 'x_skeleton001_GRP', 'x_geometry001_GRP'
    position = dict(SPINE)

    _joints(SPINE, skeleton)
    for side in 'lr':
        _joints(side_chain(side, ARM), 'x_spine003_JNT')
        _joints(side_chain(side, LEG), 'x_root001_JNT')
        position.update(side_chain(side, ARM) + side_chain(side, LEG))

    cloth = _material('x_cloth001', (0.2, 0.35, 0.65))
    skin = _material('x_skin001', (0.85, 0.62, 0.48))
    dark = _material('x_dark001', (0.18, 0.16, 0.2))
    texture = cmds.shadingNode('file', asTexture=True, name='x_cloth001_TEX')
    cmds.setAttr(texture + '.fileTextureName', FOLDER + '/hero_cloth.png',
                 type='string')
    cmds.connectAttr(texture + '.outColor', 'x_cloth001_MAT.color')

    _tube('x_torso001', (0, 9.6, 0), (0, 15.3, 0), 1.35,
          ['x_root001_JNT', 'x_spine001_JNT', 'x_spine002_JNT',
           'x_spine003_JNT'], cloth, geometry)
    _tube('x_neck001', (0, 15.2, 0), (0, 16.6, 0), 0.45,
          ['x_neck001_JNT'], skin, geometry)
    _ball('x_head001', (0, 17.6, 0.1), (1.1, 1.35, 1.2), 'x_head001_JNT',
          skin, geometry)
    for side in 'lr':
        def at(name):
            return position[side + '_' + name]

        def joint(name):
            return '%s_%s_JNT' % (side, name)
        _ball(side + '_shoulder001', at('arm001'), (.75, .75, .75),
              joint('arm001'), cloth, geometry)
        for name, start, end, radius, material in (
                ('upperArm001', 'arm001', 'arm002', .5, cloth),
                ('foreArm001', 'arm002', 'hand001', .42, skin),
                ('thigh001', 'leg001', 'leg002', .72, dark),
                ('shin001', 'leg002', 'foot001', .55, dark)):
            _tube(side + '_' + name, at(start), at(end), radius,
                  [joint(start)], material, geometry)
        for name, where, size, material in (
                ('elbow001', 'arm002', .48, skin),
                ('hand001', 'hand001', .6, skin),
                ('knee001', 'leg002', .68, dark)):
            _ball(side + '_' + name, at(where), (size,) * 3, joint(where),
                  material, geometry)
        x, _, _ = at('foot001')
        _ball(side + '_shoe001', (x, .55, .7), (.7, .55, 1.5),
              joint('foot001'), dark, geometry)

    main = _control('x_main001', (0, 0, 0), 'x_controls001_GRP', 4, color=RED)
    parent = _control('x_cog001', position['x_root001'], main, 2.6, color=RED)
    cog = parent
    cmds.parentConstraint(cog, 'x_root001_JNT', maintainOffset=True)
    for name, where in SPINE[1:]:
        parent = _control(name, where, parent, 1.9 if 'spine' in name else 1.5)
        cmds.parentConstraint(parent, name + '_JNT', maintainOffset=True)
    for side in 'lr':
        parent = 'x_spine003_CTRL'
        for name, where in side_chain(side, ARM):
            parent = _control(name, where, parent, 0.9, (1, -1, 0)
                              if side == 'l' else (-1, -1, 0), BLUE)
            cmds.parentConstraint(parent, name + '_JNT', maintainOffset=True)
        foot = _control(side + '_foot001', position[side + '_foot001'], main,
                        1.6, color=BLUE)
        x, y, _ = position[side + '_leg002']
        knee = _control(side + '_knee001', (x, y, 5), cog, .4, (0, 0, 1), BLUE)
        handle = cmds.ikHandle(name=side + '_leg001_IKH',
                               startJoint=side + '_leg001_JNT',
                               endEffector=side + '_foot001_JNT',
                               solver='ikRPsolver')[0]
        cmds.parent(handle, 'x_ik001_GRP')
        cmds.pointConstraint(foot, handle, maintainOffset=True)
        cmds.poleVectorConstraint(knee, handle)
        cmds.orientConstraint(foot, side + '_foot001_JNT', maintainOffset=True)
    cmds.setAttr('x_ik001_GRP.visibility', False)
    cmds.select(clear=True)


def break_rig():
    """The mistakes of a rushed delivery."""
    # The right arm was mirrored with a negative scale.
    cmds.setAttr('r_arm001_JNT.scaleX', -1)
    # A test pose was left on the head control.
    cmds.setAttr('x_head001_CTRL.rotateY', 35)
    # The left hand lost the control that drives it.
    node = cmds.listRelatives('l_hand001_JNT', type='parentConstraint')[0]
    pairs = cmds.listConnections(node + '.target', source=True, plugs=True,
                                 destination=False, connections=True)
    for target, source in zip(pairs[::2], pairs[1::2]):
        if not source.startswith(node):
            cmds.disconnectAttr(source, target)
    # The texture points to a missing file. (Maya relinks it by itself when a
    # file with the same name is next to the scene.)
    cmds.setAttr('x_cloth001_TEX.fileTextureName',
                 'X:/old_server/hero_cloth_final.png', type='string')
    # A test joint was left in the scene.
    cmds.createNode('joint', name='joint1')


def add_leftovers():
    """What a rig collects after being copied from project to project."""
    cmds.namespace(add='oldShow')
    for index in range(1, 25):
        name = 'oldShow:x_old%03d' % index
        _material(name, (.5, .5, .5))
        texture = cmds.shadingNode('file', asTexture=True, name=name + '_TEX')
        cmds.setAttr(texture + '.fileTextureName',
                     'X:/old_show/old%03d.png' % index, type='string')
        cmds.connectAttr(texture + '.outColor', name + '_MAT.color')
    for index in range(1, 19):
        cmds.scriptNode(name='oldShow_publish%03d' % index, scriptType=0,
                        beforeScript='// old publishing tool')


def _add_unknown(path):
    """Nodes of a plug-in that is not installed."""
    with io.open(path, encoding='utf-8') as handle:
        text = handle.read()
    nodes = ''.join(u'createNode oldRendererSettings -n "oldRender%03d";\n'
                    % i for i in range(1, 31))
    text = text.replace(u'currentUnit', u'requires -nodeType '
                        u'"oldRendererSettings" "oldRenderer" "1.0";\n'
                        u'currentUnit', 1)
    text = text.replace(u'// End of', nodes + u'// End of', 1)
    with io.open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def _key(node, attr, values):
    for frame, value in zip((1, 7, 13, 19, 25), values):
        cmds.setKeyframe(node, attribute=attr, time=frame, value=value)


def walk(namespace, offset):
    """In-place walk cycle, 24 frames."""
    def name(ctrl):
        return '%s:%s_CTRL' % (namespace, ctrl)
    _key(name('x_main001'), 'translateX', [offset] * 5)
    _key(name('x_cog001'), 'translateY', (-.5, -.1, -.5, -.1, -.5))
    _key(name('x_spine002'), 'rotateY', (-8, 0, 8, 0, -8))
    for side, sign in (('l', 1), ('r', -1)):
        step = (2.4, 0, -2.4, 0, 2.4)
        lift = (0, 0, 0, 1.6, 0) if side == 'l' else (0, 1.6, 0, 0, 0)
        _key(name(side + '_foot001'), 'translateZ', [v * sign for v in step])
        _key(name(side + '_foot001'), 'translateY', lift)
        _key(name(side + '_arm001'), 'rotateX',
             [v * sign for v in (28, 0, -28, 0, 28)])
        _key(name(side + '_arm002'), 'rotateX', (-20, -10, -20, -10, -20))


def build_shot(prop):
    cmds.file(new=True, force=True)
    for namespace, offset in (('hero', -4), ('guard', 6)):
        cmds.file(FOLDER + '/hero_rig_v002.ma', reference=True,
                  namespace=namespace)
        walk(namespace, offset)
    cmds.file(prop, reference=True, namespace='crate')
    ground = cmds.polyPlane(name='x_ground001_GEO', width=40, height=30,
                            constructionHistory=False)[0]
    cmds.sets(ground, forceElement='initialShadingGroup')
    camera = cmds.rename(cmds.camera()[0], 'shotCam')
    cmds.setAttr(camera + '.translate', 20, 18, 56)
    cmds.setAttr(camera + '.rotate', -9, 19, 0)
    cmds.playbackOptions(minTime=1, maxTime=24, animationStartTime=1,
                         animationEndTime=24)
    cmds.currentTime(1)


def build_prop():
    cmds.file(new=True, force=True)
    crate = cmds.polyCube(name='x_crate001_GEO', width=4, height=4, depth=4,
                          constructionHistory=False)[0]
    cmds.setAttr(crate + '.translate', 1, 2, -5)
    cmds.sets(crate, forceElement=_material('x_wood001', (.45, .28, .12)))


def _save(name):
    path = '%s/%s' % (FOLDER, name)
    cmds.file(rename=path)
    cmds.file(save=True, type='mayaAscii', force=True)
    return path


def write_all():
    if not os.path.isdir(FOLDER):
        os.makedirs(FOLDER)
    _write_texture(FOLDER + '/hero_cloth.png')
    copy = FOLDER + '/hero_rig_dirty_v001_clean.ma'
    if os.path.isfile(copy):  # from an earlier demo
        os.remove(copy)
    build_rig()
    _save('hero_rig_v002.ma')
    add_leftovers()
    _add_unknown(_save('hero_rig_dirty_v001.ma'))
    build_rig()
    break_rig()
    _save('hero_rig_v001.ma')
    build_prop()
    prop = _save('crate_prop_v001.ma')
    lost = _save('crate_prop_lost.ma')
    build_shot(prop)
    _save('seq010_sh020_anim_v002.ma')
    build_shot(lost)
    _save('seq010_sh020_anim_v001.ma')
    cmds.file(new=True, force=True)
    os.remove(lost)


def fight_pose():
    """Pose only the left side, ready to be mirrored."""
    for ctrl, attr, value in (
            ('l_arm001', 'rotateZ', 62), ('l_arm001', 'rotateY', -25),
            ('l_arm002', 'rotateY', -70), ('l_arm002', 'rotateZ', 20),
            ('l_foot001', 'translateZ', 3), ('l_foot001', 'translateX', 1.2),
            ('l_foot001', 'rotateY', 25), ('l_knee001', 'translateX', 1.5),
            ('x_cog001', 'translateY', -.9)):
        cmds.setAttr('%s_CTRL.%s' % (ctrl, attr), value)


def weapon():
    """Open the good rig and add a sword control that needs an offset group."""
    cmds.file(FOLDER + '/hero_rig_v002.ma', open=True, force=True)
    ctrl = cmds.circle(name=WEAPON, radius=1, normal=(0, 1, 0),
                       constructionHistory=False)[0]
    steel = _material('x_steel001', (.75, .78, .82))
    for name, size, height in (('blade', (.35, 7, .12), 4),
                               ('guard', (1.6, .25, .35), .5)):
        part = cmds.polyCube(name='r_%s001_GEO' % name, width=size[0],
                             height=size[1], depth=size[2],
                             constructionHistory=False)[0]
        cmds.setAttr(part + '.translateY', height)
        cmds.sets(part, forceElement=steel)
        cmds.parent(part, ctrl, relative=True)
    cmds.parent(ctrl, 'r_hand001_CTRL')
    cmds.xform(ctrl, worldSpace=True, translation=(-5.3, 10.9, .1),
               rotation=(70, 0, 20))
    cmds.select(ctrl)


def group_weapon(version):
    """Use Create Group on the sword control and say whether it moved."""
    import importlib
    tool = importlib.import_module('create_group.' + version)
    before = cmds.xform(WEAPON, query=True, worldSpace=True, matrix=True)
    tool.create([WEAPON])
    after = cmds.xform(WEAPON, query=True, worldSpace=True, matrix=True)
    moved = any(abs(a - b) > 1e-4 for a, b in zip(before, after))
    cmds.select(WEAPON)
    print('%s: %s' % (version, 'THE SWORD MOVED' if moved else 'ok'))
    return moved


if __name__ == '__main__':
    import maya.standalone
    maya.standalone.initialize(name='python')
    write_all()
    print('Scenes written to ' + FOLDER)
    maya.standalone.uninitialize()
