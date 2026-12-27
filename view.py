"""QWebEngineView wrapper for the desktop pet.

Responsibilities:
  - transparent background (no halos on Windows)
  - JS console passthrough (toggle DEBUG_JS)
  - mouse bridge: the spider does NOT forward mouse events to the web
    page; it turns them into Qt signals so main.py owns all interaction
    logic.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView

DEBUG_JS = False


class _Page(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, line, source_id):
        if DEBUG_JS:
            print(f"[pet.js:{line}] {message}")


class PetView(QWebEngineView):
    leftPressed = Signal(object)      # global QPoint
    dragged = Signal(object)          # global QPoint
    leftReleased = Signal()
    rightClicked = Signal()
    doubleLeftClicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setPage(_Page(self))
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setStyleSheet("background: transparent;")
        self.page().setBackgroundColor(QColor(0, 0, 0, 0))
        self._dragging = False

    def call(self, js: str) -> None:
        """Fire-and-forget JS call. `window.pet &&` guards the loading phase."""
        self.page().runJavaScript(js)

    # ------------------------------------------------------------------
    # Mouse bridge: deliberately NOT forwarded to the web page, so the
    # widget-level handlers below always run.
    # ------------------------------------------------------------------
    def mousePressEvent(self, event):
        pos = event.globalPosition().toPoint()
        if event.button() == Qt.LeftButton:
            self._dragging = True
            self.leftPressed.emit(pos)
        elif event.button() == Qt.RightButton:
            self.rightClicked.emit()

    def mouseMoveEvent(self, event):
        if self._dragging:
            self.dragged.emit(event.globalPosition().toPoint())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._dragging:
            self._dragging = False
            self.leftReleased.emit()

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.doubleLeftClicked.emit()

    def contextMenuEvent(self, event):
        event.ignore()  # suppress the web-engine context menu
