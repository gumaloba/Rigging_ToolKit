# -*- coding: utf-8 -*-
"""Qt for Maya 2016 (PySide) and Maya 2017 or later (PySide2), and the look."""
from __future__ import absolute_import, division, print_function

try:
    from PySide2 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide import QtCore, QtGui
    QtWidgets = QtGui

BACK, PANEL, FIELD, LINE = '#3b3b3b', '#444444', '#2e2e2e', '#555555'
TEXT, QUIET = '#e2e2e2', '#a3a3a3'
ACTION, ACTION_HOVER = '#4d7fa3', '#5b91b8'
# The colours riggers give to left, centre and right controls.
LEFT, CENTER, RIGHT = '#6a9fe0', '#e3c04f', '#e0705f'
ERROR, WARNING, GOOD = '#e0604f', '#e0ac3f', '#73b06f'

STYLE = '''
#rigLab { background: %(PANEL)s; }
#rigLab QLabel { color: %(TEXT)s; background: transparent; }
#rigLab QLabel#quiet { color: %(QUIET)s; }
#rigLab QLabel#result { font-size: 15px; font-weight: 600; }
#rigLab QFrame#side { background: %(BACK)s; }
#rigLab QFrame#note { background: %(BACK)s; border-radius: 3px; }
#rigLab QPushButton { background: #5a5a5a; color: %(TEXT)s; border: 0;
    border-radius: 3px; padding: 7px 14px; }
#rigLab QPushButton:hover { background: #686868; }
#rigLab QPushButton:pressed { background: #4a4a4a; }
#rigLab QPushButton:focus { border: 1px solid %(TEXT)s; }
#rigLab QPushButton:disabled { background: #4b4b4b; color: #7d7d7d; }
#rigLab QPushButton#main { background: %(ACTION)s; color: white;
    font-weight: 600; padding: 9px 18px; }
#rigLab QPushButton#main:hover { background: %(ACTION_HOVER)s; }
#rigLab QPushButton#main:disabled { background: #4b4b4b; color: #7d7d7d; }
#rigLab QPushButton#tab { background: transparent; color: %(QUIET)s;
    border-radius: 0; border-bottom: 2px solid transparent;
    padding: 10px 16px; font-size: 13px; }
#rigLab QPushButton#tab:hover { color: %(TEXT)s; }
#rigLab QPushButton#tab:focus { color: white; }
#rigLab QPushButton#tab:checked { color: white; font-weight: 600;
    border-bottom: 2px solid %(ACTION_HOVER)s; }
#rigLab QTreeWidget { background: %(FIELD)s; color: %(TEXT)s; border: 0;
    border-radius: 3px; outline: 0; }
#rigLab QTreeWidget::item { min-height: 24px; }
#rigLab QTreeWidget::item:hover { background: #3a3a3a; }
#rigLab QTreeWidget::item:selected { background: %(ACTION)s; color: white; }
''' % globals()


def color(value, alpha=255):
    out = QtGui.QColor(value)
    out.setAlpha(alpha)
    return out


def label(text='', kind='', wrap=False):
    out = QtWidgets.QLabel(text)
    if kind:
        out.setObjectName(kind)
    out.setWordWrap(wrap)
    return out


def button(text, action, kind='', tip=''):
    out = QtWidgets.QPushButton(text)
    if kind:
        out.setObjectName(kind)
    out.setToolTip(tip)
    out.setCursor(QtCore.Qt.PointingHandCursor)
    out.clicked.connect(lambda *_: action())
    return out


def row(*items):
    """Horizontal layout; None is a stretch."""
    out = QtWidgets.QHBoxLayout()
    out.setSpacing(8)
    for item in items:
        if item is None:
            out.addStretch(1)
        else:
            out.addWidget(item)
    return out


def dot(value, size=12):
    pixmap = QtGui.QPixmap(size, size)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    painter.setPen(QtCore.Qt.NoPen)
    painter.setBrush(color(value))
    painter.drawEllipse(1, 1, size - 2, size - 2)
    painter.end()
    return QtGui.QIcon(pixmap)
