"""The 'How to play' window: a section list on the left, the rules in plain English on the right."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QTextBrowser, QVBoxLayout)

from .. import guide

CSS = """
<style>
body { font-family: 'Segoe UI', Calibri, sans-serif; font-size: 11pt; color: #1f1b16; }
h2 { color: #364a27; margin-top: 4px; }
h3 { color: #364a27; }
th { font-size: 10pt; }
li { margin-bottom: 4px; }
</style>
"""


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How to play 1572: The Lost Expedition")
        self.resize(1000, 720)
        self.setWindowFlag(Qt.WindowMaximizeButtonHint, True)
        self.listw = QListWidget()
        self.listw.setFixedWidth(250)
        for sid, title, _fn in guide.SECTIONS:
            it = QListWidgetItem(title)
            it.setData(Qt.UserRole, sid)
            self.listw.addItem(it)
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find in this page… (Enter)")
        self.find.returnPressed.connect(self._find_next)
        self.prev_btn = QPushButton("◀ Previous")
        self.next_btn = QPushButton("Next ▶")
        self.prev_btn.clicked.connect(lambda: self._step(-1))
        self.next_btn.clicked.connect(lambda: self._step(1))
        close = QPushButton("Close")
        close.clicked.connect(self.close)
        bar = QHBoxLayout()
        bar.addWidget(self.find, 1)
        bar.addWidget(self.prev_btn)
        bar.addWidget(self.next_btn)
        bar.addWidget(close)
        right = QVBoxLayout()
        right.addWidget(self.view, 1)
        right.addLayout(bar)
        lay = QHBoxLayout(self)
        lay.addWidget(self.listw)
        lay.addLayout(right, 1)
        self.listw.currentRowChanged.connect(self._show)
        self.listw.setCurrentRow(0)

    def show_section(self, sec_id: str):
        for i in range(self.listw.count()):
            if self.listw.item(i).data(Qt.UserRole) == sec_id:
                self.listw.setCurrentRow(i)
                break
        self.show()
        self.raise_()
        self.activateWindow()

    def _show(self, row: int):
        if row < 0:
            return
        sid = self.listw.item(row).data(Qt.UserRole)
        self.view.setHtml(CSS + guide.section_html(sid))
        self.view.verticalScrollBar().setValue(0)
        self.prev_btn.setEnabled(row > 0)
        self.next_btn.setEnabled(row < self.listw.count() - 1)

    def _step(self, d: int):
        self.listw.setCurrentRow(max(0, min(self.listw.count() - 1, self.listw.currentRow() + d)))

    def _find_next(self):
        text = self.find.text()
        if text and not self.view.find(text):
            self.view.moveCursor(self.view.textCursor().Start)
            self.view.find(text)
