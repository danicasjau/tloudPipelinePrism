# ///////////////////////////////////////////////////////////////////////////////////////
# usdTreeViewer - USD hierarchy tree viewer and USDA text editor
# by 2LOUD - Displays USD stage hierarchy with syntax highlighting and editing
# ///////////////////////////////////////////////////////////////////////////////////////
import sys
import os
import tempfile
import re

from PySide6.QtWidgets import (
    QApplication, QMainWindow,
    QPlainTextEdit, QWidget,
    QVBoxLayout, QHBoxLayout,
    QLineEdit, QLabel, QPushButton, QTextEdit
)
from PySide6.QtGui import (
    QColor, QTextCharFormat,
    QSyntaxHighlighter, QFont,
    QPainter, QTextCursor, QKeySequence, QAction, QTextDocument
)
from PySide6.QtCore import Qt, QRect, QSize

from Addons.PrismUSDviewer.usdt import Usd




# -----------------------------
# Syntax Highlighter
# -----------------------------
class UsdHighlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)

        self.rules = []

        def fmt(color, bold=False):
            f = QTextCharFormat()
            f.setForeground(QColor(color))
            if bold:
                f.setFontWeight(QFont.Bold)
            return f

        keywords = [
            "def", "class", "over",
            "variantSet", "uniform",
            "custom", "prepend", "append"
        ]

        for word in keywords:
            self.rules.append((rf"\b{word}\b", fmt("#569CD6", True)))

        self.rules.append((r'\b(Xform|Scope|Mesh|Material|Shader)\b',
                           fmt("#4EC9B0", True)))

        self.rules.append((r'"[^"]*"', fmt("#CE9178")))
        self.rules.append((r'\b\d+(\.\d+)?\b', fmt("#B5CEA8")))
        self.rules.append((r'#.*', fmt("#6A9955")))

    def highlightBlock(self, text):
        for pattern, format in self.rules:
            for match in re.finditer(pattern, text):
                start, end = match.span()
                self.setFormat(start, end - start, format)


# -----------------------------
# Line Numbers
# -----------------------------
class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_width(), 0)

    def paintEvent(self, event):
        self.editor.line_number_area_paint(event)


# -----------------------------
# Code Viewer
# -----------------------------
class CodeViewer(QPlainTextEdit):
    def __init__(self):
        super().__init__()

        self.setReadOnly(True)
        self.setFont(QFont("Consolas", 10))
        self.setLineWrapMode(QPlainTextEdit.NoWrap)

        self.lineNumberArea = LineNumberArea(self)

        self.blockCountChanged.connect(self.update_line_number_width)
        self.updateRequest.connect(self.update_line_number_area)
        self.update_line_number_width(0)

        UsdHighlighter(self.document())
        self.folded_blocks = set()

    # ---- Line Numbers ----
    def line_number_width(self):
        digits = len(str(self.blockCount()))
        return 10 + self.fontMetrics().horizontalAdvance('9') * digits

    def update_line_number_width(self, _):
        self.setViewportMargins(self.line_number_width(), 0, 0, 0)

    def update_line_number_area(self, rect, dy):
        if dy:
            self.lineNumberArea.scroll(0, dy)
        else:
            self.lineNumberArea.update(
                0, rect.y(),
                self.lineNumberArea.width(),
                rect.height()
            )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.lineNumberArea.setGeometry(
            QRect(cr.left(), cr.top(),
                  self.line_number_width(),
                  cr.height())
        )

    def line_number_area_paint(self, event):
        painter = QPainter(self.lineNumberArea)
        painter.fillRect(event.rect(), QColor("#1e1e1e"))

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()
        top = int(self.blockBoundingGeometry(block)
                  .translated(self.contentOffset()).top())
        bottom = top + int(self.blockBoundingRect(block).height())

        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible():
                number = str(block_number + 1)
                painter.setPen(QColor("#858585"))
                painter.drawText(
                    0, top,
                    self.lineNumberArea.width() - 5,
                    self.fontMetrics().height(),
                    Qt.AlignRight,
                    number
                )

            block = block.next()
            top = bottom
            bottom = top + int(self.blockBoundingRect(block).height())
            block_number += 1

    # ---- Folding ----
    def mouseDoubleClickEvent(self, event):
        cursor = self.cursorForPosition(event.pos())
        block = cursor.block()
        if "{" in block.text():
            self.toggle_fold(block)
        super().mouseDoubleClickEvent(event)

    def toggle_fold(self, start_block):
        start_line = start_block.blockNumber()

        if start_line in self.folded_blocks:
            self.unfold_block(start_block)
            self.folded_blocks.remove(start_line)
        else:
            self.fold_block(start_block)
            self.folded_blocks.add(start_line)

        self.viewport().update()

    def fold_block(self, start_block):
        depth = 0
        block = start_block.next()

        while block.isValid():
            text = block.text()

            if "{" in text:
                depth += 1
            if "}" in text:
                if depth == 0:
                    break
                depth -= 1

            block.setVisible(False)
            block = block.next()

    def unfold_block(self, start_block):
        depth = 0
        block = start_block.next()

        while block.isValid():
            text = block.text()
            block.setVisible(True)

            if "{" in text:
                depth += 1
            if "}" in text:
                if depth == 0:
                    break
                depth -= 1

            block = block.next()


# -----------------------------
# Search Bar Widget
# -----------------------------
class SearchBar(QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor

        self.matches = []
        self.current_index = -1

        layout = QHBoxLayout()
        layout.setContentsMargins(5, 5, 5, 5)

        self.label = QLabel("Find:")
        self.input = QLineEdit()

        self.prev_btn = QPushButton("⬆")
        self.next_btn = QPushButton("⬇")

        self.case_btn = QPushButton("Aa")
        self.case_btn.setCheckable(True)

        self.counter = QLabel("0 / 0")

        layout.addWidget(self.label)
        layout.addWidget(self.input)
        layout.addWidget(self.prev_btn)
        layout.addWidget(self.next_btn)
        layout.addWidget(self.case_btn)
        layout.addWidget(self.counter)

        self.setLayout(layout)
        self.hide()

        self.input.textChanged.connect(self.search_all)
        self.next_btn.clicked.connect(self.find_next)
        self.prev_btn.clicked.connect(self.find_previous)

    # --------------------------------
    # Search all matches
    # --------------------------------
    def search_all(self):
        text = self.input.text()
        self.matches.clear()
        self.current_index = -1

        if not text:
            self.editor.setExtraSelections([])
            self.counter.setText("0 / 0")
            return

        flags = QTextDocument.FindFlags()
        if self.case_btn.isChecked():
            flags |= QTextDocument.FindCaseSensitively

        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.Start)

        while True:
            cursor = self.editor.document().find(text, cursor, flags)
            if cursor.isNull():
                break
            self.matches.append(cursor)

        if self.matches:
            self.current_index = 0

        self.highlight_matches()
        self.update_counter()

    # --------------------------------
    # Highlight logic
    # --------------------------------
    def highlight_matches(self):
        extra = []

        for i, cursor in enumerate(self.matches):
            sel = QTextEdit.ExtraSelection()
            sel.cursor = cursor

            if i == self.current_index:
                sel.format.setBackground(QColor("#FFB454"))  # active match
            else:
                sel.format.setBackground(QColor("#44475a"))  # other matches

            extra.append(sel)

        self.editor.setExtraSelections(extra)

        if self.current_index >= 0:
            self.editor.setTextCursor(self.matches[self.current_index])

    # --------------------------------
    # Navigation
    # --------------------------------
    def find_next(self):
        if not self.matches:
            return

        self.current_index = (self.current_index + 1) % len(self.matches)
        self.highlight_matches()
        self.update_counter()

    def find_previous(self):
        if not self.matches:
            return

        self.current_index = (self.current_index - 1) % len(self.matches)
        self.highlight_matches()
        self.update_counter()

    def update_counter(self):
        if not self.matches:
            self.counter.setText("0 / 0")
        else:
            self.counter.setText(
                f"{self.current_index + 1} / {len(self.matches)}"
            )


# -----------------------------
# Main Window
# -----------------------------
class MainWindow(QMainWindow):
    def __init__(self, file_path):
        super().__init__()

        self.setWindowTitle("USD ASCII Viewer")
        self.resize(1200, 800)

        self.viewer = CodeViewer()
        self.search_bar = SearchBar(self.viewer)

        layout = QVBoxLayout()
        layout.addWidget(self.search_bar)
        layout.addWidget(self.viewer)

        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        # Ctrl+F shortcut
        find_action = QAction("Find", self)
        find_action.setShortcut(QKeySequence("Ctrl+F"))
        find_action.triggered.connect(self.toggle_search)
        self.addAction(find_action)

        ascii_text = self.convert_to_usda(file_path)
        self.viewer.setPlainText(ascii_text)

    def toggle_search(self):
        self.search_bar.setVisible(not self.search_bar.isVisible())
        if self.search_bar.isVisible():
            self.search_bar.input.setFocus()

    def convert_to_usda(self, file_path):
        stage = Usd.Stage.Open(file_path)

        tmp = tempfile.NamedTemporaryFile(
            suffix=".usda",
            delete=False
        )
        tmp.close()

        stage.GetRootLayer().Export(tmp.name)

        with open(tmp.name, "r", encoding="utf-8") as f:
            text = f.read()

        os.unlink(tmp.name)
        return text


# -----------------------------
# Run App
# -----------------------------
if __name__ == "__main__":

    if len(sys.argv) < 2:
        print("Usage: python usd_ascii_viewer.py <file.usd/usda/usdc>")
        sys.exit(1)

    file_path = sys.argv[1]

    if not os.path.exists(file_path):
        print("File not found.")
        sys.exit(1)

    app = QApplication(sys.argv)
    window = MainWindow(file_path)
    window.show()
    sys.exit(app.exec())
