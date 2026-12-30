# -*- coding: utf-8 -*-
"""One window for the three tools: check, clean and mirror.

    from rigqa import panel; panel.show()

Checking only reads the scene. Cleaning writes a copy. Mirroring changes the
pose and can be undone.
"""
from __future__ import absolute_import, division, print_function

import os

import maya.cmds as cmds

from mirror_pose import tool as pose
from rig_cleaner import cleaner
from rigqa import checks, markers

WINDOW = 'rigQaPanel'
RED, AMBER, GREEN = (.68, .24, .22), (.72, .55, .16), (.24, .52, .32)
BLUE, GREY = (.22, .42, .62), (.32, .32, .32)
COLORS = {'PASS': GREEN, 'WARNINGS': AMBER, 'FAIL': RED}
MAX_ROWS = 150
BAR = 220
_state = {'found': [], 'before': {}}


def collect():
    """Return (status, rows, nodes) for the open scene, errors first."""
    found = sorted(checks.run_all(), key=lambda f: f['severity'] != 'error')
    _state['found'] = found
    severities = set(f['severity'] for f in found)
    status = ('FAIL' if checks.ERROR in severities else
              'WARNINGS' if severities else 'PASS')
    rows = ['%s   %s   %s   %s' % (f['severity'].upper(), f['code'],
                                   f['node'].split('|')[-1], f['message'])
            for f in found]
    return status, rows, [f['node'] for f in found]


def _camera():
    for name in [cmds.getPanel(withFocus=True)] + \
            (cmds.getPanel(visiblePanels=True) or []):
        if name and cmds.getPanel(typeOf=name) == 'modelPanel':
            camera = cmds.modelPanel(name, query=True, camera=True)
            if cmds.nodeType(camera) == 'camera':
                camera = cmds.listRelatives(camera, parent=True,
                                            fullPath=True)[0]
            return camera
    return None


def _status(name, text, color):
    cmds.text(WINDOW + name, edit=True, label=text, backgroundColor=color)


def _empty(layout):
    for child in cmds.layout(layout, query=True, childArray=True) or []:
        cmds.deleteUI(layout + '|' + child)


# Check ---------------------------------------------------------------------

def _select(node):
    if node and cmds.objExists(node):
        cmds.select(node, noExpand=True)


def _check(*_):
    markers.clear()
    checks.use_profile(cmds.optionMenu(WINDOW + 'Profile', query=True,
                                       value=True))
    status, rows, _nodes = collect()
    found = _state['found']
    errors = sum(f['severity'] == 'error' for f in found)
    _status('CheckStatus', '%s     %d errors     %d warnings' % (
        status, errors, len(found) - errors), COLORS[status])
    box = cmds.columnLayout(WINDOW + 'Rows', query=True, fullPathName=True)
    _empty(box)
    for item in found[:MAX_ROWS]:
        row = cmds.rowLayout(parent=box, numberOfColumns=3, height=24,
                             columnWidth3=(170, 190, 300), adjustableColumn=3)
        cmds.text(parent=row, width=170, height=22, backgroundColor=RED
                  if item['severity'] == 'error' else AMBER,
                  label=markers.TITLES.get(item['code'], item['code']))
        cmds.button(parent=row, width=190, height=22,
                    label=item['node'].split('|')[-1] or '-',
                    command=lambda _, node=item['node']: _select(node))
        cmds.text(parent=row, align='left', label='  ' + item['message'])
    if len(found) > MAX_ROWS:
        cmds.text(parent=box, height=24, label='... and %d more'
                  % (len(found) - MAX_ROWS))
    _mark()


def _mark(*_):
    if not cmds.checkBox(WINDOW + 'Mark', query=True, value=True):
        markers.clear()
        return
    markers.show(_state['found'], _camera())


# Clean ---------------------------------------------------------------------

def _bars(before, after=None):
    """Red bar: leftovers found. Green bar: leftovers after cleaning."""
    top = max(list(before.values()) + [1])
    for key, _label in cleaner.LABELS:
        count = before[key]
        cmds.text(WINDOW + 'Bar' + key, edit=True, label=str(count),
                  width=max(28, int(BAR * count / top)),
                  backgroundColor=RED if count else GREEN)
        cmds.text(WINDOW + 'Left' + key, edit=True,
                  label='' if after is None else str(after[key]),
                  width=28 if after is None else
                  max(28, int(BAR * after[key] / top)),
                  backgroundColor=GREY if after is None else
                  AMBER if after[key] else GREEN)


def _scan(*_):
    before = dict((k, len(v)) for k, v in cleaner.scan().items())
    _bars(before)
    total = sum(before.values())
    _status('CleanStatus', '%d leftovers found' % total if total
            else 'Nothing to clean', RED if total else GREEN)


def _clean(*_):
    source = cmds.file(query=True, sceneName=True)
    if not source or cmds.file(query=True, modified=True):
        _status('CleanStatus', 'Save the scene first', AMBER)
        return
    base, ext = os.path.splitext(source)
    chosen = [k for k, _label in cleaner.LABELS
              if cmds.checkBox(WINDOW + 'Use' + k, query=True, value=True)]
    found = cleaner.scan()
    if not any(found[key] for key in chosen):
        _status('CleanStatus', 'Nothing to clean', GREEN)
        return
    _status('CleanStatus', 'Cleaning a copy and comparing both rigs...', BLUE)
    cmds.refresh(force=True)
    try:
        result = cleaner.clean_copy(source, base + '_clean' + ext, chosen)
    except ValueError as error:
        _status('CleanStatus', str(error), AMBER)
        return
    _bars(result['before'], result['after'])
    if result['changed']:
        _status('CleanStatus', 'Do not use the copy: %d nodes changed'
                % len(result['changed']), RED)
    else:
        _status('CleanStatus', 'Rig works the same     %d joints     '
                '%d controls     %d leftovers removed' % (
                    result['joints'], result['controls'],
                    sum(result['before'].values()) -
                    sum(result['after'].values())),
                GREEN)


# Mirror --------------------------------------------------------------------

def _pose(action, text):
    try:
        result = action()
    except pose.NeedsRestPose as error:
        _status('PoseStatus', str(error), AMBER)
        return
    alone = result['no_partner']
    label = '%s     %d controls' % (text, len(result['done']))
    if result['adapted']:
        label += '     %d adapted' % len(result['adapted'])
    if alone:
        label += '     No partner: ' + ', '.join(
            checks.leaf(c) for c in alone[:3])
    if result['blocked']:
        label += '     Blocked: ' + ', '.join(
            checks.leaf(c) for c in result['blocked'][:3])
    _status('PoseStatus', label, AMBER if alone or result['blocked'] else
            GREEN)


def _save_rest(*_):
    _status('PoseStatus', 'Rest pose saved     %d controls'
            % pose.save_rest(), GREEN)


# Window --------------------------------------------------------------------

def _tab(tabs, title):
    layout = cmds.columnLayout(parent=tabs, adjustableColumn=True,
                               rowSpacing=6, columnAttach=('both', 6))
    cmds.tabLayout(tabs, edit=True, tabLabel=(layout, title))
    cmds.separator(style='none', height=2)
    return layout


def _status_line(name, text):
    cmds.text(WINDOW + name, label=text, height=32, font='boldLabelFont',
              backgroundColor=GREY)


def show(tab=1):
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title='Maya Pipeline QA Lab', widthHeight=(780, 380),
                closeCommand=lambda *_: markers.clear())
    tabs = cmds.tabLayout(WINDOW + 'Tabs', innerMarginWidth=4)

    _tab(tabs, 'Rig QA')
    cmds.rowLayout(numberOfColumns=3, adjustableColumn=1,
                   columnAttach3=('both', 'both', 'both'),
                   columnOffset3=(0, 8, 8))
    cmds.button(label='Check this scene', height=34, command=_check,
                backgroundColor=BLUE)
    cmds.optionMenu(WINDOW + 'Profile', label='Rules')
    for name in checks.profiles():
        cmds.menuItem(label=name)
    cmds.optionMenu(WINDOW + 'Profile', edit=True,
                    value=checks.profile['name'])
    cmds.checkBox(WINDOW + 'Mark', label='Show in the 3D view', value=True,
                  changeCommand=_mark)
    cmds.setParent('..')
    _status_line('CheckStatus', 'Not checked yet')
    cmds.scrollLayout(height=230, childResizable=True)
    cmds.columnLayout(WINDOW + 'Rows', adjustableColumn=True)

    _tab(tabs, 'Rig Cleaner')
    cmds.rowLayout(numberOfColumns=2, adjustableColumn=1,
                   columnWidth2=(380, 370), columnAttach2=('both', 'both'),
                   columnOffset2=(0, 8))
    cmds.button(label='Find leftovers', height=34, command=_scan,
                backgroundColor=BLUE)
    cmds.button(label='Save a clean copy', height=34, command=_clean,
                backgroundColor=BLUE)
    cmds.setParent('..')
    _status_line('CleanStatus', 'Not checked yet')
    widths = [(1, 230), (2, BAR + 15), (3, BAR + 15)]
    cmds.rowColumnLayout(numberOfColumns=3, columnWidth=widths,
                         rowSpacing=(1, 5), columnAlign=[(1, 'left')])
    for title in ('Remove', 'Before', 'After'):
        cmds.text(label=title, align='left', font='boldLabelFont')
    for key, label in cleaner.LABELS:
        cmds.checkBox(WINDOW + 'Use' + key, label=label,
                      value=key in cleaner.DEFAULT)
        for name in ('Bar', 'Left'):
            cmds.rowLayout(numberOfColumns=1, height=26)
            cmds.text(WINDOW + name + key, label='', width=28, height=24,
                      backgroundColor=GREY)
            cmds.setParent('..')

    _tab(tabs, 'Mirror Pose')
    cmds.text(label='Select controls, or nothing to use the whole rig.',
              align='left', height=24)
    cmds.rowLayout(numberOfColumns=5, columnWidth5=(149,) * 5)
    for label, action, done in (
            ('Left to right', lambda: pose.mirror('l'), 'Left to right'),
            ('Right to left', lambda: pose.mirror('r'), 'Right to left'),
            ('Swap sides', pose.flip, 'Sides swapped'),
            ('Reset', pose.reset, 'Reset')):
        cmds.button(label=label, width=145, height=56,
                    backgroundColor=GREY if label == 'Reset' else BLUE,
                    command=lambda _, a=action, d=done: _pose(a, d))
    cmds.button(label='Save rest pose', width=145, height=56,
                backgroundColor=GREY, command=_save_rest)
    cmds.setParent('..')
    _status_line('PoseStatus', 'Ready')

    cmds.tabLayout(tabs, edit=True, selectTabIndex=tab)
    cmds.showWindow(WINDOW)
    cmds.window(WINDOW, edit=True, widthHeight=(780, 380))
