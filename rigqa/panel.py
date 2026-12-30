# -*- coding: utf-8 -*-
"""Rig QA panel for the open scene.

    from rigqa import panel; panel.show()

It only reads the scene. Selecting a row selects the node.
"""
from __future__ import absolute_import, division, print_function

import maya.cmds as cmds

from rigqa import checks

WINDOW = 'rigQaPanel'
COLORS = {'PASS': (.25, .5, .3), 'WARNINGS': (.6, .48, .15),
          'FAIL': (.6, .22, .2)}
_nodes = []


def collect():
    """Return (status, rows, nodes) for the open scene, errors first."""
    found = sorted(checks.run_all(), key=lambda f: f['severity'] != 'error')
    severities = set(f['severity'] for f in found)
    status = ('FAIL' if checks.ERROR in severities else
              'WARNINGS' if severities else 'PASS')
    rows = ['%s   %s   %s   %s' % (f['severity'].upper(), f['code'],
                                   f['node'].split('|')[-1], f['message'])
            for f in found]
    return status, rows, [f['node'] for f in found]


def _check(*_):
    status, rows, _nodes[:] = collect()
    errors = sum(r.startswith('ERROR') for r in rows)
    cmds.text(WINDOW + 'Status', edit=True, backgroundColor=COLORS[status],
              label='%s   -   %d errors, %d warnings' % (
                  status, errors, len(rows) - errors))
    cmds.textScrollList(WINDOW + 'List', edit=True, removeAll=True)
    if rows:
        cmds.textScrollList(WINDOW + 'List', edit=True, append=rows)


def _select(*_):
    index = cmds.textScrollList(WINDOW + 'List', query=True,
                                selectIndexedItem=True)
    node = _nodes[index[0] - 1] if index else ''
    if node and cmds.objExists(node):
        cmds.select(node)


def show():
    if cmds.window(WINDOW, exists=True):
        cmds.deleteUI(WINDOW)
    cmds.window(WINDOW, title='Rig QA', widthHeight=(720, 300))
    form = cmds.formLayout()
    button = cmds.button(label='Check this scene', height=34, command=_check)
    status = cmds.text(WINDOW + 'Status', label='Not checked yet', height=28)
    rows = cmds.textScrollList(WINDOW + 'List', selectCommand=_select)
    cmds.formLayout(form, edit=True, attachForm=[
        (button, 'top', 6), (button, 'left', 6), (button, 'right', 6),
        (status, 'left', 6), (status, 'right', 6), (rows, 'left', 6),
        (rows, 'right', 6), (rows, 'bottom', 6)],
        attachControl=[(status, 'top', 6, button), (rows, 'top', 6, status)])
    cmds.showWindow(WINDOW)
