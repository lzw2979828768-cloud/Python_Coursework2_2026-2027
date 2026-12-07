"""Shared PyQt5 controls for the PCL-inspired desktop presentation.

AI-assisted presentation refactor, December 2026. Native combo semantics are
preserved; only the independent popup window's rectangular backing is removed.
"""

from PyQt5.QtCore import QEvent, Qt
from PyQt5.QtWidgets import QComboBox, QFrame, QListView


class RoundedComboBox(QComboBox):
    """A native model/view combo with a transparent, rounded popup shell."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())
        popup = self.view().window()
        popup.setObjectName("informationPopup")
        popup.setWindowFlags(popup.windowFlags() | Qt.FramelessWindowHint
                             | Qt.NoDropShadowWindowHint)
        popup.setAttribute(Qt.WA_TranslucentBackground, True)
        popup.setFrameShape(QFrame.NoFrame)
        self._popup = popup
        popup.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self._popup and event.type() == QEvent.Paint:
            return True
        return super().eventFilter(watched, event)
