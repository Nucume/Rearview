# SPDX-License-Identifier: GPL-3.0-or-later
"""Tray icon (StatusNotifierItem on KDE) with the quick actions."""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QIcon, QWindow
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .backend import Backend


class Tray(QObject):
    def __init__(self, backend: Backend, window: QWindow, icon: QIcon) -> None:
        super().__init__()
        self.backend = backend
        self.window = window
        self.icon = QSystemTrayIcon(icon, self)
        self.icon.setToolTip("Rearview")

        self.menu = QMenu()
        self.status_action = self.menu.addAction("Rearview")
        self.status_action.setEnabled(False)
        self.menu.addSeparator()
        for label, length in (("Save last 30 s", "30"), ("Save last 1 min", "60"),
                              ("Save whole buffer", "full")):
            action = self.menu.addAction(QIcon.fromTheme("document-save"), label)
            action.triggered.connect(lambda _=False, n=length: backend.save(n))
        self.menu.addSeparator()
        self.pause_action: QAction = self.menu.addAction("Pause")
        self.pause_action.triggered.connect(backend.togglePause)
        self.menu.addSeparator()
        self.menu.addAction(QIcon.fromTheme("window"), "Open Rearview").triggered.connect(
            self.show_window)
        self.menu.addAction(QIcon.fromTheme("folder-videos"),
                            "Open clips folder").triggered.connect(backend.openFolder)
        self.menu.addSeparator()
        self.menu.addAction(QIcon.fromTheme("application-exit"), "Quit Rearview").triggered.connect(
            backend.quitAll)

        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._on_activated)
        backend.statusChanged.connect(self._update)
        self._update()
        self.icon.show()

    def _update(self) -> None:
        state = self.backend.recorderState
        self.status_action.setText(f"Rearview · {self.backend.statusText}")
        self.icon.setToolTip(f"Rearview · {self.backend.statusText}")
        self.pause_action.setText("Resume" if state == "paused" else "Pause")
        self.pause_action.setIcon(QIcon.fromTheme(
            "media-playback-start" if state == "paused" else "media-playback-pause"))
        self.pause_action.setEnabled(state in ("recording", "paused"))

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.window.isVisible():
                self.window.hide()
            else:
                self.show_window()

    def show_window(self) -> None:
        self.window.show()
        self.window.raise_()
        self.window.requestActivate()
