# -*- coding: utf-8 -*-
"""What each problem causes and what to do, in plain words."""
from __future__ import absolute_import, division, print_function

ADVICE = {
    'CTRL_NOT_ZEROED': (
        'The control has a pose stored in it.',
        'When an animator resets the control, that part of the rig jumps.',
        'Rigging: move the pose to the offset group.'),
    'CTRL_NO_OFFSET': (
        'The control has no group above it to hold its position.',
        'It cannot be placed without leaving values in its channels.',
        'Rigging: add an offset group.'),
    'JOINT_SCALE': (
        'The joint is scaled or mirrored with a negative scale.',
        'The mesh can deform badly or look inside out.',
        'Rigging: mirror the joint again with scale 1.'),
    'DUPLICATE_NAME': (
        'Several nodes share the same name.',
        'Tools can act on the wrong one or stop.',
        'Rigging: give each node its own name.'),
    'NAME_CONVENTION': (
        'The name does not follow the studio rules.',
        'Tools that search by name do not find it.',
        'Rigging: rename it.'),
    'SIDE_NAME_MISMATCH': (
        'Left and right names almost match: probably a typo.',
        'Mirroring skips this control.',
        'Rigging: make both names match.'),
    'JOINT_OUTSIDE_ROOT': (
        'A joint is outside the main skeleton.',
        'It can break the export or be a forgotten test.',
        'Rigging: delete it or parent it to the skeleton.'),
    'CONSTRAINT_NO_SOURCE': (
        'The constraint lost the object that drives it.',
        'The animator moves the control and nothing happens.',
        'Rigging: connect the driver again.'),
    'SKIN_NOT_WORKING': (
        'The skin has joints but no mesh.',
        'The joints move and the character stays still.',
        'Open the file in the Maya version that saved it. Do not save it here.'),
    'NEWER_MAYA': (
        'The file was saved in a newer Maya.',
        'Saving it here can lose data.',
        'Open it in the version that saved it.'),
    'MISSING_TEXTURE': (
        'A texture file is not where the scene expects it.',
        'The surface renders grey or black.',
        'Surfacing: fix the path or publish the file.'),
    'MISSING_REFERENCE': (
        'The shot uses a file that no longer exists.',
        'A character or prop is missing from the shot.',
        'Layout: point the reference to the published file.'),
    'EMPTY_SCENE': (
        'There is nothing to check in this scene.', '', 'Open a rig or a shot.'),
}
