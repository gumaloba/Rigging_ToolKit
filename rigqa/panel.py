# -*- coding: utf-8 -*-
"""Rig Lab: one dockable window to check, clean and pose a rig.

    from rigqa import panel; panel.show()

Checking only reads the scene. Cleaning writes a copy. Posing can be undone.
"""
from __future__ import absolute_import, division, print_function

import os

import maya.api.OpenMaya as om2
import maya.cmds as cmds
import maya.utils
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin

from mirror_pose import tool as pose
from rig_cleaner import cleaner
from rigqa import checks, markers, qt
from rigqa.advice import ADVICE
from rigqa.qt import QtCore, QtGui, QtWidgets
from rigqa.rigmap import RigMap

NAME = 'rigLab'
TITLE = 'Rig Lab'
NARROW = 640
COLORS = {'PASS': qt.GOOD, 'WARNINGS': qt.WARNING, 'FAIL': qt.ERROR}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AREAS = (('Controls', 'at rest, with an offset group, left and right names'),
         ('Joints', 'scale 1, inside the main skeleton'),
         ('Names', 'studio rules, no duplicates'),
         ('Constraints and skins', 'connected and working'),
         ('Files', 'textures, references and Maya version'))
_window = None


def collect():
    """Return (status, rows, nodes) for the open scene, errors first."""
    status, found = _collect()
    rows = ['%s   %s   %s   %s' % (f['severity'].upper(), f['code'],
                                   f['node'].split('|')[-1], f['message'])
            for f in found]
    return status, rows, [f['node'] for f in found]


def _collect():
    found = sorted(checks.run_all(), key=lambda f: f['severity'] != 'error')
    severities = set(f['severity'] for f in found)
    return ('FAIL' if checks.ERROR in severities else
            'WARNINGS' if severities else 'PASS'), found


def plural(count, word):
    return '%d %s%s' % (count, word, '' if count == 1 else 's')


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


class Page(QtWidgets.QWidget):
    """A tool: its main button on top and the result under it."""

    def __init__(self, lab):
        super(Page, self).__init__()
        self.lab = lab
        self.box = QtWidgets.QVBoxLayout(self)
        self.box.setContentsMargins(16, 16, 16, 14)
        self.box.setSpacing(10)
        self.result = qt.label('', 'result')
        self.detail = qt.label('', 'quiet', wrap=True)

    def say(self, text, detail='', tint=qt.TEXT):
        self.result.setText(text)
        self.result.setStyleSheet('color: %s' % tint)
        self.detail.setText(detail)
        self.detail.setVisible(bool(detail))

    def scene_changed(self):
        pass

    def selection_changed(self):
        pass


class CheckPage(Page):

    def __init__(self, lab):
        super(CheckPage, self).__init__(lab)
        self.found = []
        self.rules = QtWidgets.QComboBox()
        self.rules.addItems(checks.profiles())
        self.rules.setCurrentIndex(
            checks.profiles().index(checks.profile['name']))
        self.rules.setToolTip('lab: strict names and one skeleton.\n'
                              'flexible: other naming styles and modular '
                              'skeletons.')
        self.labels = QtWidgets.QCheckBox('Labels in the 3D view')
        self.labels.setChecked(True)
        self.labels.setToolTip('They are never saved with the scene.')
        self.labels.toggled.connect(lambda *_: self.mark())
        self.box.addLayout(qt.row(
            qt.button('Check scene', self.check, 'main'), None,
            qt.label('Rules', 'quiet'), self.rules))
        self.box.addWidget(self.result)
        self.box.addWidget(self.detail)
        self.list = QtWidgets.QTreeWidget()
        self.list.setHeaderHidden(True)
        self.list.setColumnCount(2)
        self.list.setIndentation(16)
        self.list.itemSelectionChanged.connect(self.choose)
        self.list.itemDoubleClicked.connect(lambda *_: self.frame())
        self.box.addWidget(self.list, 1)
        self.note = QtWidgets.QFrame()
        self.note.setObjectName('note')
        note = QtWidgets.QVBoxLayout(self.note)
        note.setContentsMargins(12, 10, 12, 10)
        self.advice = qt.label('', wrap=True)
        note.addWidget(self.advice)
        self.box.addWidget(self.note)
        self.copy = qt.button('Copy report', self.copy_report,
                              tip='Copy the list as text for a bug report.')
        self.box.addLayout(qt.row(self.labels, None, self.copy))
        self.scene_changed()

    def scene_changed(self):
        self.found = []
        self.list.clear()
        self.lab.map.spots = []
        self.note.hide()
        self.copy.setEnabled(False)
        self.say('Ready to check', 'Nothing in the scene will change.')
        self._areas('#7a7a7a')

    def _areas(self, tint):
        """With no problems to list, show what the check covers."""
        self.list.clear()
        for name, text in AREAS:
            row = QtWidgets.QTreeWidgetItem(self.list, [name, text])
            row.setIcon(0, qt.dot(tint))
            row.setForeground(1, QtGui.QBrush(qt.color(qt.QUIET)))
            row.setFlags(QtCore.Qt.ItemIsEnabled)
        self.list.setColumnWidth(0, 190)

    def check(self):
        markers.clear()
        checks.use_profile(self.rules.currentText())
        with self.lab.busy():
            status, self.found = _collect()
        errors = sum(f['severity'] == 'error' for f in self.found)
        warnings = len(self.found) - errors
        parts = [plural(n, w) for n, w in ((errors, 'error'),
                                           (warnings, 'warning')) if n]
        self.say({'PASS': 'Ready to publish',
                  'WARNINGS': 'Can be published, with warnings',
                  'FAIL': 'Do not publish yet'}[status],
                 ' and '.join(parts) or 'No problems found.', COLORS[status])
        self._fill()
        if not self.found:
            self._areas(qt.GOOD)
        self.lab.map.refresh()
        self._spots()
        self.mark()

    def _fill(self):
        self.list.blockSignals(True)
        self.list.clear()
        groups = {}
        for item in self.found:
            code = item['code']
            tint = qt.ERROR if item['severity'] == 'error' else qt.WARNING
            if code not in groups:
                groups[code] = QtWidgets.QTreeWidgetItem(self.list)
                groups[code].setIcon(0, qt.dot(tint))
                font = groups[code].font(0)
                font.setBold(True)
                groups[code].setFont(0, font)
                groups[code].setData(0, QtCore.Qt.UserRole, code)
            row = QtWidgets.QTreeWidgetItem(groups[code], [
                item['node'].split('|')[-1] or 'Scene', item['message']])
            row.setToolTip(1, item['message'])
            row.setForeground(1, QtGui.QBrush(qt.color(qt.QUIET)))
            row.setData(0, QtCore.Qt.UserRole, code)
            row.setData(0, QtCore.Qt.UserRole + 1, item['node'])
        for code, group in groups.items():
            count = group.childCount()
            group.setText(0, markers.TITLES.get(code, code) + (
                '  (%d)' % count if count > 1 else ''))
            group.setExpanded(count <= 6)
        self.list.setColumnWidth(0, 250)
        self.list.blockSignals(False)
        self.note.hide()
        self.copy.setEnabled(bool(self.found))

    def _spots(self):
        spots = []
        for item in self.found:
            point = markers.position(item['node'])
            if point:
                spots.append((point[0], point[1], qt.ERROR
                              if item['severity'] == 'error' else qt.WARNING,
                              markers.TITLES.get(item['code'], item['code']),
                              item['node']))
        self.lab.map.spots = spots[::-1]  # errors on top
        self.lab.map.current = None
        self.lab.map.update()

    def mark(self):
        if self.labels.isChecked():
            markers.show(self.found, _camera())
        else:
            markers.clear()

    def choose(self):
        items = self.list.selectedItems()
        if not items:
            return
        what, effect, fix = ADVICE.get(
            items[0].data(0, QtCore.Qt.UserRole), ('', '', ''))
        self.advice.setText('<b>%s</b><br>%s<br><span style="color:%s">%s'
                            '</span>' % (what, effect, qt.QUIET, fix))
        self.note.setVisible(bool(what))
        node = items[0].data(0, QtCore.Qt.UserRole + 1)
        self.lab.map.current = node
        if node and cmds.objExists(node):
            cmds.select(node, noExpand=True)
        self.lab.map.read_selection()

    def pick(self, node):
        """A spot was clicked on the map."""
        for index in range(self.list.topLevelItemCount()):
            group = self.list.topLevelItem(index)
            for child in range(group.childCount()):
                row = group.child(child)
                if row.data(0, QtCore.Qt.UserRole + 1) == node:
                    group.setExpanded(True)
                    self.list.setCurrentItem(row)
                    self.list.scrollToItem(row)
                    return

    def frame(self):
        camera = _camera()
        if camera and cmds.ls(selection=True, dagObjects=True):
            cmds.viewFit(camera, fitFactor=.5)

    def copy_report(self):
        name = os.path.basename(cmds.file(query=True, sceneName=True)) or \
            'Unsaved scene'
        lines = ['%s: %s' % (name, self.detail.text())] + [
            '[%s] %s: %s - %s' % (
                f['severity'], markers.TITLES.get(f['code'], f['code']),
                f['node'].split('|')[-1] or 'Scene', f['message'])
            for f in self.found]
        QtWidgets.QApplication.clipboard().setText('\n'.join(lines))
        self.copy.setText('Copied')
        QtCore.QTimer.singleShot(1500, lambda: self.copy.setText('Copy report'))


class Bar(QtWidgets.QWidget):
    """Leftovers of one kind: red when found, green when gone."""

    def __init__(self):
        super(Bar, self).__init__()
        self.setMinimumSize(170, 24)
        self.before = self.after = None
        self.top = 1
        self.shown = 0.0

    def set(self, before, after, top):
        self.before, self.after, self.top = before, after, top or 1
        self.shown = float(before or 0)
        self.update()

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        painter.setPen(QtCore.Qt.NoPen)
        full = self.width() - 90.0
        painter.setBrush(qt.color(qt.FIELD))
        painter.drawRoundedRect(QtCore.QRectF(0, 7, full, 10), 3, 3)
        if self.before is None:
            return
        done = self.after is not None
        length = full * self.shown / self.top
        if self.shown > 0:
            painter.setBrush(qt.color(qt.WARNING if done and self.after
                                      else qt.ERROR))
            painter.drawRoundedRect(QtCore.QRectF(0, 7, max(length, 5), 10),
                                    3, 3)
        elif done and self.before:
            painter.setBrush(qt.color(qt.GOOD))
            painter.drawRoundedRect(QtCore.QRectF(0, 7, full, 10), 3, 3)
        painter.setPen(qt.color(qt.TEXT if self.before else qt.QUIET))
        text = 'None' if not self.before else str(self.before) if not done \
            else 'Removed %d' % (self.before - self.after) \
            if self.before != self.after else 'Kept %d' % self.after
        painter.drawText(QtCore.QRectF(full + 10, 0, 80, 24),
                         int(QtCore.Qt.AlignVCenter), text)


class CleanPage(Page):

    TIPS = {'unknown': 'Nodes of plug-ins that are not installed here.',
            'plugins': 'Plug-ins that the file asks for and Maya cannot find.',
            'scripts': 'The rig may need them: ask rigging before removing.',
            'shading': 'Nothing in the scene uses them.',
            'namespaces': 'Empty folders of names from other files.'}

    def __init__(self, lab):
        super(CleanPage, self).__init__(lab)
        self.clean_button = qt.button('Save clean copy', self.clean, 'main')
        self.box.addLayout(qt.row(
            qt.button('Find leftovers', self.scan, 'main'),
            self.clean_button, None))
        self.box.addWidget(self.result)
        self.box.addWidget(self.detail)
        grid = QtWidgets.QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(10)
        grid.setColumnStretch(1, 1)
        self.use, self.bars = {}, {}
        for index, (key, text) in enumerate(cleaner.LABELS):
            self.use[key] = QtWidgets.QCheckBox(text)
            self.use[key].setChecked(key in cleaner.DEFAULT)
            self.use[key].setToolTip(self.TIPS[key])
            self.bars[key] = Bar()
            grid.addWidget(self.use[key], index, 0)
            grid.addWidget(self.bars[key], index, 1)
        self.box.addSpacing(6)
        self.box.addLayout(grid)
        self.box.addStretch(1)
        self.box.addWidget(qt.label(
            'Scripts stay unless you tick them: the rig may need them.',
            'quiet', wrap=True))
        self.line = QtCore.QTimeLine(600, self)
        self.line.valueChanged.connect(self._step)
        self.scene_changed()

    def scene_changed(self):
        self.clean_button.setEnabled(False)
        for bar in self.bars.values():
            bar.set(None, None, 1)
        self.say('Find what other projects left behind',
                 'Your file is never changed: the result is a copy.')

    def _step(self, value):
        for bar in self.bars.values():
            if bar.after is not None:
                bar.shown = bar.before + (bar.after - bar.before) * value
                bar.update()

    def scan(self):
        with self.lab.busy():
            before = dict((k, len(v)) for k, v in cleaner.scan().items())
        for key, bar in self.bars.items():
            bar.set(before[key], None, max(before.values()))
        total = sum(before.values())
        self.clean_button.setEnabled(bool(total))
        self.say('%s found' % plural(total, 'leftover') if total
                 else 'Nothing to clean', 'Choose what to remove, then save a '
                 'clean copy.' if total else 'No leftovers in this scene.',
                 qt.WARNING if total else qt.GOOD)

    def clean(self):
        source = cmds.file(query=True, sceneName=True)
        if not source or cmds.file(query=True, modified=True):
            self.say('Save the scene first',
                     'The copy is made from the saved file.', qt.WARNING)
            return
        chosen = [k for k, box in self.use.items() if box.isChecked()]
        if not any(self.bars[k].before for k in chosen):
            self.say('Tick something to remove', '', qt.WARNING)
            return
        base, ext = os.path.splitext(source)
        self.say('Cleaning a copy...', 'Both rigs will be posed and compared.')
        QtWidgets.QApplication.processEvents()
        try:
            self.lab.quiet = True
            with self.lab.busy():
                result = cleaner.clean_copy(source, base + '_clean' + ext,
                                            chosen)
        except ValueError as error:
            self.say('No copy was made', str(error), qt.WARNING)
            return
        finally:
            self.lab.quiet = False
        self.lab.pages['check'].scene_changed()
        self.lab.pages['pose'].scene_changed()
        self.lab.read_scene()
        for key, bar in self.bars.items():
            bar.set(result['before'][key], result['after'][key],
                    max(result['before'].values()))
        self.clean_button.setEnabled(False)
        name = os.path.basename(base) + '_clean' + ext
        if result['changed']:
            self.say('Do not use the copy', '%s moved or are missing in %s.'
                     % (plural(len(result['changed']), 'node'), name),
                     qt.ERROR)
        else:
            self.say('The clean rig works the same',
                     '%s and %s compared, at rest and posed. Now open: %s' % (
                         plural(result['joints'], 'joint'),
                         plural(result['controls'], 'control'), name), qt.GOOD)
        self.line.stop()
        self.line.start()


class SideButton(QtWidgets.QPushButton):
    """A big button that shows the direction with the colours of the sides."""

    def __init__(self, text, start, end, action):
        super(SideButton, self).__init__(text)
        self.start, self.end = start, end
        self.setMinimumHeight(84)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.clicked.connect(lambda *_: action())

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        box = QtCore.QRectF(self.rect()).adjusted(1, 1, -1, -1)
        painter.setPen(QtGui.QPen(qt.color('#ffffff'), 1) if self.hasFocus()
                       else QtCore.Qt.NoPen)
        painter.setBrush(qt.color('#4e4e4e' if self.isDown() else
                                  '#666666' if self.underMouse() else
                                  '#5a5a5a'))
        painter.drawRoundedRect(box, 4, 4)
        middle, y = self.width() / 2.0, 32.0
        both = self.text() == 'Swap sides'
        for x, name in ((middle - 34, self.start), (middle + 34, self.end)):
            painter.setPen(QtCore.Qt.NoPen)
            painter.setBrush(qt.color(name))
            painter.drawEllipse(QtCore.QPointF(x, y), 9, 9)
        pen = QtGui.QPen(qt.color(qt.TEXT), 2)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        painter.setPen(pen)
        left, right = middle - 17, middle + 17
        painter.drawLine(QtCore.QPointF(left, y), QtCore.QPointF(right, y))
        for tip, back in ((right, -6),) + (((left, 6),) if both else ()):
            for lift in (-5, 5):
                painter.drawLine(QtCore.QPointF(tip, y),
                                 QtCore.QPointF(tip + back, y + lift))
        painter.setPen(qt.color(qt.TEXT))
        painter.drawText(QtCore.QRectF(0, 50, self.width(), 26),
                         int(QtCore.Qt.AlignCenter), self.text())


class PosePage(Page):

    def __init__(self, lab):
        super(PosePage, self).__init__(lab)
        self.scope = qt.label('', wrap=True)
        self.box.addWidget(self.scope)
        self.box.addLayout(qt.row(
            SideButton('Left to right', qt.LEFT, qt.RIGHT, lambda: self.run(
                lambda: pose.mirror('l'), 'Left copied to right')),
            SideButton('Swap sides', qt.LEFT, qt.RIGHT, lambda: self.run(
                pose.flip, 'Sides swapped')),
            SideButton('Right to left', qt.RIGHT, qt.LEFT, lambda: self.run(
                lambda: pose.mirror('r'), 'Right copied to left'))))
        self.box.addSpacing(4)
        self.box.addWidget(self.result)
        self.box.addWidget(self.detail)
        self.box.addStretch(1)
        self.save = qt.button('Save rest pose', self.save_rest, tip=(
            'Only for rigs that are not at rest with every control at zero.\n'
            'Put the rig in its neutral pose first.'))
        self.box.addLayout(qt.row(
            qt.button('Reset pose', lambda: self.run(pose.reset, 'Pose reset'),
                      tip='Back to the rest pose.'),
            self.save, None, qt.button('Undo', self.undo)))
        self.scene_changed()

    def scene_changed(self):
        self.say('Pose one side, then copy it',
                 'Click controls on the map, or drag around several.')
        self.selection_changed()

    def selection_changed(self):
        count = len([c for c in self.lab.map.controls
                     if c in self.lab.map.selected])
        self.scope.setText('Acts on <b>%s</b>' % (
            plural(count, 'selected control') if count else 'the whole rig'))

    def undo(self):
        try:
            cmds.undo()
        except RuntimeError:  # nothing to undo
            return
        self.lab.map.refresh()
        self.say('Undone')

    def save_rest(self):
        self.save.setObjectName('')
        self.setStyleSheet('')
        self.say('Rest pose saved', '%s. Lasts until you open another scene.'
                 % plural(pose.save_rest(), 'control'), qt.GOOD)

    def run(self, action, done):
        try:
            with self.lab.busy():
                result = action()
        except pose.NeedsRestPose as error:
            self.save.setObjectName('main')
            self.setStyleSheet(' ')  # apply the new style of the button
            self.say('Save the rest pose first', '%s. Undo your pose, press '
                     'Save rest pose, and pose again.'
                     % str(error).split(': ')[-1], qt.WARNING)
            return
        notes = []
        for key, text in (('no_partner', 'Without a partner'),
                          ('blocked', 'Cannot be moved')):
            names = [checks.leaf(c) for c in result[key]]
            if names:
                notes.append('%s: %s%s' % (text, ', '.join(names[:3]),
                                           '...' if len(names) > 3 else ''))
        self.say(done, '. '.join([plural(len(result['done']), 'control')]
                                 + notes),
                 qt.WARNING if notes else qt.GOOD)
        self.lab.map.refresh()


class _Busy(object):
    def __enter__(self):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)

    def __exit__(self, *_):
        QtWidgets.QApplication.restoreOverrideCursor()


class RigLab(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    busy = _Busy

    def __init__(self, parent=None):
        super(RigLab, self).__init__(parent=parent)
        self.setObjectName(NAME)
        self.setAttribute(QtCore.Qt.WA_StyledBackground, True)
        self.setWindowTitle(TITLE)
        self.setStyleSheet(qt.STYLE)
        self.setMinimumSize(410, 420)
        self.resize(860, 560)

        side = self.side = QtWidgets.QFrame()
        side.setObjectName('side')
        side_box = QtWidgets.QVBoxLayout(side)
        side_box.setContentsMargins(12, 12, 12, 10)
        self.name = qt.label('', wrap=True)
        self.count = qt.label('', 'quiet')
        self.map = RigMap()
        self.legend = qt.label(
            '<span style="color:%s">Left</span>&nbsp;&nbsp; '
            '<span style="color:%s">Center</span>&nbsp;&nbsp; '
            '<span style="color:%s">Right</span>' % (
                qt.LEFT, qt.CENTER, qt.RIGHT))
        for item in (self.name, self.count):
            side_box.addWidget(item)
        side_box.addWidget(self.map, 1)
        side_box.addWidget(self.legend)

        self.stack = QtWidgets.QStackedWidget()
        self.tabs = QtWidgets.QButtonGroup(self)
        bar = QtWidgets.QHBoxLayout()
        bar.setContentsMargins(8, 0, 12, 0)
        bar.setSpacing(0)
        self.pages = {}
        for index, (key, text, page) in enumerate((
                ('check', 'Check', CheckPage), ('clean', 'Clean', CleanPage),
                ('pose', 'Pose', PosePage))):
            tab = qt.button(text, lambda k=key: self.open(k), 'tab')
            tab.setCheckable(True)
            self.tabs.addButton(tab, index)
            bar.addWidget(tab)
            self.pages[key] = page(self)
            self.stack.addWidget(self.pages[key])
        bar.addStretch(1)
        bar.addWidget(qt.button('Add to shelf', add_to_shelf, 'tab',
                                'Put a button for this window on the shelf '
                                'that is open now.'))
        main = QtWidgets.QVBoxLayout()
        main.setSpacing(0)
        main.addLayout(bar)
        main.addWidget(self.stack, 1)
        box = QtWidgets.QHBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        box.addWidget(side, 2)
        box.addLayout(main, 3)

        self.map.on_spot = self.pages['check'].pick
        self.map.on_select = self.pages['pose'].selection_changed
        self.quiet = False
        # These callbacks run at once; the scriptJob ones wait until Maya is
        # idle and would erase the result of a cleaning.
        self.callbacks = [om2.MSceneMessage.addCallback(
            event, lambda *_: self.scene_changed()) for event in (
                om2.MSceneMessage.kAfterOpen, om2.MSceneMessage.kAfterNew)]
        self.jobs = [cmds.scriptJob(event=(name, action)) for name, action in (
            ('SelectionChanged', self.selection_changed),
            ('DragRelease', self.map.refresh),
            ('timeChanged', self.time_changed))]
        self.scene_changed()
        self.open('check')

    def open(self, key):
        keys = ['check', 'clean', 'pose']
        self.tabs.button(keys.index(key)).setChecked(True)
        self.stack.setCurrentWidget(self.pages[key])
        self.legend.setVisible(key == 'pose')
        self.map.set_mode(key)
        self.map.refresh()

    def resizeEvent(self, event):
        """Docked in a narrow column, the tools matter more than the map."""
        super(RigLab, self).resizeEvent(event)
        self.side.setVisible(event.size().width() >= NARROW)

    def scene_changed(self):
        """Another scene is open: forget the results."""
        if self.quiet:
            return
        self.read_scene()
        for page in self.pages.values():
            page.scene_changed()

    def read_scene(self):
        self.map.refresh()
        name = os.path.basename(cmds.file(query=True, sceneName=True))
        self.name.setText('<b>%s</b>' % (name or 'Unsaved scene'))
        self.count.setText('%s, %s' % (
            plural(len(self.map.joints), 'joint'),
            plural(len(self.map.controls), 'control')))

    def time_changed(self):
        """Follow the timeline, but never slow down playback."""
        if self.map.isVisible() and not cmds.play(query=True, state=True):
            self.map.refresh()

    def selection_changed(self):
        self.map.read_selection()
        self.pages['pose'].selection_changed()

    def finish(self):
        """Remove the 3D labels and stop listening to the scene."""
        jobs, self.jobs = self.jobs, []
        for job in jobs:
            if cmds.scriptJob(exists=job):
                maya.utils.executeDeferred(cmds.scriptJob, kill=job)
        callbacks, self.callbacks = self.callbacks, []
        if callbacks:
            om2.MMessage.removeCallbacks(callbacks)
        markers.clear()

    def closeEvent(self, event):
        self.finish()
        super(RigLab, self).closeEvent(event)

    def dockCloseEventTriggered(self):
        self.finish()


def add_to_shelf():
    """A button on the shelf that is open now."""
    import maya.mel as mel
    shelf = cmds.tabLayout(mel.eval('$rigLabShelf = $gShelfTopLevel'),
                           query=True, selectTab=True)
    code = ("import sys\npath = '%s'\nif path not in sys.path:\n"
            "    sys.path.insert(0, path)\nfrom rigqa import panel\n"
            "panel.show()" % ROOT.replace('\\', '/'))
    return cmds.shelfButton(parent=shelf, label=TITLE, annotation=TITLE,
                            image='kinJoint.png', sourceType='python',
                            command=code)


def close():
    global _window
    if _window is not None:
        try:
            _window.finish()
            _window.close()
            _window.deleteLater()
        except RuntimeError:  # Maya already deleted it
            pass
        _window = None
    control = NAME + 'WorkspaceControl'
    if hasattr(cmds, 'workspaceControl') and \
            cmds.workspaceControl(control, exists=True):
        cmds.deleteUI(control)


def show(page='check'):
    """Open the window. It can be docked like any other Maya panel."""
    global _window
    close()
    _window = RigLab()
    _window.show(dockable=True)
    _window.open(page)
    return _window
