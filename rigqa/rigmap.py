# -*- coding: utf-8 -*-
"""A front view of the rig, drawn from the joints and controls in the scene."""
from __future__ import absolute_import, division, print_function

import maya.cmds as cmds

from rigqa import checks, qt
from rigqa.qt import QtCore, QtGui, QtWidgets

SIDES = {'l': qt.LEFT, 'r': qt.RIGHT}
MAX_JOINTS = 3000
MARGIN, REACH = 26, 9


def side_color(name):
    leaf = checks.leaf(name)
    return SIDES.get(leaf[0] if leaf[1:2] == '_' else '', qt.CENTER)


def read_scene():
    """Return joints {node: (x, y)}, bones and controls {node: (x, y)}."""
    def place(node):
        x, y, _z = cmds.xform(node, query=True, worldSpace=True,
                              rotatePivot=True)
        return x, y
    joints = dict((j, place(j)) for j in checks.joints()[:MAX_JOINTS])
    bones = []
    for joint in joints:
        parent = joint.rpartition('|')[0]
        while parent and parent not in joints:
            parent = parent.rpartition('|')[0]
        if parent:
            bones.append((parent, joint))
    return joints, bones, dict((c, place(c)) for c in checks.controls())


class RigMap(QtWidgets.QWidget):
    """Click a control to select it; Shift adds; drag to select several."""

    def __init__(self, parent=None):
        super(RigMap, self).__init__(parent)
        self.setMinimumSize(230, 300)
        self.setMouseTracking(True)
        self.mode = 'check'
        self.joints, self.bones, self.controls = {}, [], {}
        self.spots = []  # (x, y, colour, text, node)
        self.on_spot = None
        self.on_select = None
        self.selected = set()
        self.current = None
        self.hover = None
        self.band = None

    def refresh(self):
        self.joints, self.bones, self.controls = read_scene()
        self.read_selection()

    def read_selection(self):
        self.selected = set(cmds.ls(selection=True, long=True) or [])
        self.update()

    def set_mode(self, mode):
        self.mode, self.hover = mode, None
        self.update()

    # Drawing

    def _fit(self):
        points = list(self.joints.values()) + list(self.controls.values()) + \
            [s[:2] for s in self.spots]
        if not points:
            return None
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        width, height = max(xs) - min(xs), max(ys) - min(ys)
        scale = min((self.width() - 2.0 * MARGIN) / (width or 1),
                    (self.height() - 2.0 * MARGIN) / (height or 1))
        return scale, (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def _at(self, point, fit):
        scale, x, y = fit
        return QtCore.QPointF(self.width() / 2.0 + (point[0] - x) * scale,
                              self.height() / 2.0 - (point[1] - y) * scale)

    def paintEvent(self, _event):
        painter = QtGui.QPainter(self)
        painter.setRenderHint(QtGui.QPainter.Antialiasing)
        fit = self._fit()
        if not fit:
            painter.setPen(qt.color(qt.QUIET))
            painter.drawText(self.rect().adjusted(20, 0, -20, 0),
                             int(QtCore.Qt.AlignCenter |
                                 QtCore.Qt.TextWordWrap),
                             'Open a rig to see it here.')
            return
        posing = self.mode == 'pose'
        for parent, joint in self.bones:
            tint = side_color(joint) if posing else '#8c8c8c'
            pen = QtGui.QPen(qt.color(tint, 150 if posing else 255), 3)
            pen.setCapStyle(QtCore.Qt.RoundCap)
            painter.setPen(pen)
            painter.drawLine(self._at(self.joints[parent], fit),
                             self._at(self.joints[joint], fit))
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(qt.color('#8c8c8c'))
        if not posing:
            for point in self.joints.values():
                painter.drawEllipse(self._at(point, fit), 2.5, 2.5)
        for node, point in sorted(self.controls.items()):
            chosen = node in self.selected
            if not posing and not chosen:
                continue
            painter.setBrush(qt.color('#ffffff' if chosen else
                                      side_color(node)))
            size = 6.5 if chosen or node == self.hover else 4.5
            painter.drawEllipse(self._at(point, fit), size, size)
        if self.mode == 'check':
            for spot in self.spots:
                self._draw_spot(painter, spot, fit)
        if self.band:
            painter.setPen(qt.color('#ffffff', 160))
            painter.setBrush(qt.color('#ffffff', 25))
            painter.drawRect(self.band)

    def _draw_spot(self, painter, spot, fit):
        center = self._at(spot[:2], fit)
        active = spot[4] in (self.current, self.hover)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(qt.color(spot[2], 80))
        painter.drawEllipse(center, 15 if active else 10, 15 if active else 10)
        painter.setPen(QtGui.QPen(qt.color('#ffffff'), 2) if active
                       else QtCore.Qt.NoPen)
        painter.setBrush(qt.color(spot[2]))
        painter.drawEllipse(center, 5, 5)

    # Mouse

    def _near(self, position):
        fit = self._fit()
        if not fit:
            return None
        if self.mode == 'check':
            options = [(s[4], s[:2]) for s in self.spots]
        elif self.mode == 'pose':
            options = list(self.controls.items())
        else:
            return None
        best = (REACH + 4, None)
        for node, point in options:
            away = self._at(point, fit) - position
            best = min(best, ((away.x() ** 2 + away.y() ** 2) ** .5, node),
                       key=lambda item: item[0])
        return best[1]

    def mousePressEvent(self, event):
        self.start = event.pos()

    def mouseMoveEvent(self, event):
        if event.buttons() & QtCore.Qt.LeftButton and self.mode == 'pose':
            self.band = QtCore.QRect(self.start, event.pos()).normalized()
            self.update()
            return
        node = self._near(event.pos())
        if node == self.hover:
            return
        self.hover = node
        self.setCursor(QtCore.Qt.PointingHandCursor if node
                       else QtCore.Qt.ArrowCursor)
        texts = [s[3] for s in self.spots if s[4] == node] \
            if self.mode == 'check' else []
        self.setToolTip('\n'.join([checks.leaf(node)] + texts) if node else '')
        self.update()

    def leaveEvent(self, _event):
        self.hover = None
        self.update()

    def mouseReleaseEvent(self, event):
        band, self.band = self.band, None
        add = bool(event.modifiers() & QtCore.Qt.ShiftModifier)
        if band and band.width() + band.height() > 8:
            fit = self._fit()
            nodes = [n for n, p in self.controls.items()
                     if band.contains(self._at(p, fit).toPoint())]
        else:
            node = self._near(event.pos())
            nodes = [node] if node else []
        if self.mode == 'check':
            if nodes and self.on_spot:
                self.on_spot(nodes[0])
        elif self.mode == 'pose':
            if nodes:
                cmds.select(nodes, add=add)
            elif not add:
                cmds.select(clear=True)
            self.read_selection()
            if self.on_select:
                self.on_select()
        self.update()
