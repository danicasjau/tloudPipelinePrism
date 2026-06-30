# ///////////////////////////////////////////////////////////////////////////////////////
# maya_charImport - Maya character import interface with USD browser
# by 2LOUD - Asset selection dialog and import functionality for Maya character workflows
# ///////////////////////////////////////////////////////////////////////////////////////
import sys
import os
import json
from pathlib import Path

sys.path.append(r"C:\Program Files\Prism2\PythonLibs\Python3\PySide")

try:
    from PySide6 import QtWidgets, QtCore, QtGui
    import maya.cmds as cmds
except Exception:
    print("Error: PySide6 or Maya not available")


###########################################
## IMPORTLIB
###########################################
sys.path.append(r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\Plugins\tloudPipeline\Scripts")
import importlib
import Prism_tloudPipeline_Variables as Prism_tloudPipeline_Variables
importlib.reload(Prism_tloudPipeline_Variables)
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()


# ─────────────────────────────────────────────
#  Global Config
# ─────────────────────────────────────────────
class Config:
    projectDirectory = r"P:\VFX_Project_30\2LOUD\Spotlight"

    def __init__(self):
        self.version    = "v2.0.2"
        self.pluginName = "maya_charImport"

        self.projectDirectory = tVars.PROJECT_ROOT
        self.assetInfoPath    = tVars.ASSETS_PATH
        print(tVars.assetInfoPath)
        self.assetsPath       = tVars.assetInfoPath + r"\assetInfo.json"
        self.exportFolderName = "export"

CONF = Config()

# ─────────────────────────────────────────────
#  Layout / style constants
# ─────────────────────────────────────────────
CARD_W       = 140   # fixed card width
CARD_H       = 160   # fixed card height  (rectangular, not square)
IMG_H        = 150   # image section inside the card
GRID_COLS    = 5     # fixed number of columns
GRID_SPACING = 8

STYLE = """
/* ── Window ────────────────────────────── */
QDialog {
    background: #2b2b2b;
    font-size: 12px;
}

/* ── Asset card button ───────────────────── */
QPushButton[assetBtn="true"] {
    border: 2px solid transparent;
    border-radius: 3px;
}
QPushButton[assetBtn="true"]:hover  { border-color: #569cd6;}
QPushButton[assetBtn="true"]:checked { border-color: #569cd6;}
"""

# ─────────────────────────────────────────────
#  Data helpers
# ─────────────────────────────────────────────
def getCharacters():
    if not os.path.exists(CONF.assetsPath):
        print(f"[AssetPicker] JSON not found: {CONF.assetsPath}")
        return {}
    try:
        with open(CONF.assetsPath, "r", encoding="utf-8") as f:
            raw = json.load(f)
        asset_data = raw.get("assets", {})
        print("=" * 10, "Starting to load data", "=" * 10)
        filtered = {}
        for name, data in asset_data.items():
            try:
                if str(data["metadata"]["asset_type"]["value"]).lower() == "character":
                    print("Character found:", name)
                    filtered[name] = data          # FIX: was append({name, data})
            except Exception:
                pass
        return filtered
    except Exception as e:
        print(f"[AssetPicker] ERROR reading JSON: {e}")
        return {}


def assetHasProduct(asset_data, product_list):
    try:
        rel_path   = asset_data["metadata"]["path"]["value"]
        exportpath = os.path.join(CONF.projectDirectory, rel_path, CONF.exportFolderName)
    except Exception:
        return True

    if not os.path.exists(exportpath):
        return True

    for product in product_list:
        master = os.path.join(exportpath, product, "master")
        if os.path.exists(master):
            return True

    return False


def findImageByName(name):
    confi = Config()
    candidate = os.path.join(tVars.assetInfoPath, f"{name}_preview.jpg")
    if os.path.exists(candidate):
        return candidate
    drive    = tVars.assetInfoPath[:2]
    fallback = os.path.join(drive + "\\", "fallbacks", "noFileBig.jpg")
    return fallback


# ─────────────────────────────────────────────
#  Maya Master Finder
# ─────────────────────────────────────────────
def findMayaMaster(asset_data, asset_name, import_type):
    print(f"finding master: {asset_data} | {asset_name} | {import_type}")
    try:
        rel_path = asset_data["metadata"]["path"]["value"]
    except Exception:
        print("not found rel_path")
        return None

    base_dir = os.path.join(
        CONF.projectDirectory, "03_Production", "Assets", rel_path, CONF.exportFolderName, import_type, "master"
    )
    print("finding asset on : ", base_dir)
    if not os.path.exists(base_dir):
        return None

    ma_file = os.path.join(base_dir, f"{asset_name}_{import_type}_master.ma")
    mb_file = os.path.join(base_dir, f"{asset_name}_{import_type}_master.mb")

    if os.path.exists(ma_file):
        return ma_file
    if os.path.exists(mb_file):
        return mb_file
    return None


def reference_maya_scene(file_path):
    try:
        namespace = Path(file_path).stem
        cmds.file(
            file_path,
            reference=True,
            namespace=namespace,
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
        )
        print(f"[AssetPicker] Referenced: {file_path}")
    except Exception as e:
        print(f"[AssetPicker] Reference failed: {e}")


# ─────────────────────────────────────────────
#  Asset Card  (fixed rectangular widget)
# ─────────────────────────────────────────────
class AssetCard(QtWidgets.QWidget):
    """
    Fixed-size rectangular card: image on top, name label at bottom.
    Selection state drives the button's checked property so the CSS
    :checked rule highlights it.
    """

    def __init__(self, image_path: str, name: str, asset_data: dict):
        super().__init__()
        self.name        = name
        self.selected    = False
        self._asset_data = asset_data

        self.setFixedSize(CARD_W, CARD_H)

        # ── outer layout ─────────────────────────
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── image button ──────────────────────────
        self.button = QtWidgets.QPushButton()
        self.button.setProperty("assetBtn", True)
        self.button.setCheckable(True)
        self.button.setFixedSize(CARD_W, IMG_H)

        pixmap = QtGui.QPixmap(image_path)
        if not pixmap.isNull():
            pixmap = pixmap.scaled(CARD_W - 4, IMG_H - 4,
                                   QtCore.Qt.KeepAspectRatioByExpanding,
                                   QtCore.Qt.SmoothTransformation)
        self.button.setIcon(QtGui.QIcon(pixmap))
        self.button.setIconSize(QtCore.QSize(CARD_W - 4, IMG_H - 4))

        # ── name label ────────────────────────────
        self.label = QtWidgets.QLabel(name)
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setFixedSize(CARD_W, CARD_H - IMG_H)
        self.label.setWordWrap(False)
        font = self.label.font()
        font.setPointSize(9)
        self.label.setFont(font)
        # Elide long names with "…"
        metrics = QtGui.QFontMetrics(font)
        elided  = metrics.elidedText(name, QtCore.Qt.ElideRight, CARD_W - 8)
        self.label.setText(elided)
        self.label.setToolTip(name)

        layout.addWidget(self.button)
        layout.addWidget(self.label)


# ─────────────────────────────────────────────
#  Search bar composite widget
# ─────────────────────────────────────────────
class SearchBar(QtWidgets.QWidget):
    """
    QLineEdit with an embedded clear [✕] button on the right.
    textChanged signal mirrors the inner QLineEdit.
    """
    textChanged = QtCore.Signal(str)

    def __init__(self, placeholder="Search…", parent=None):
        super().__init__(parent)

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self._edit = QtWidgets.QLineEdit()
        self._edit.setPlaceholderText(placeholder)
        self._edit.textChanged.connect(self.textChanged)
        self._edit.textChanged.connect(self._toggle_clear)

        self._clear_btn = QtWidgets.QToolButton()
        self._clear_btn.setText("✕")
        self._clear_btn.setCursor(QtCore.Qt.ArrowCursor)
        self._clear_btn.setVisible(False)
        self._clear_btn.setStyleSheet(
            "QToolButton { border: none; color: #888; font-size: 11px; }"
            "QToolButton:hover { color: #d4d4d4; }"
        )
        self._clear_btn.clicked.connect(self._edit.clear)

        # Embed clear button as right-margin action area
        self._edit.setTextMargins(2, 0, 22, 0)
        layout.addWidget(self._edit)

        # Overlay clear button inside the line edit
        self._clear_btn.setParent(self._edit)
        self._clear_btn.setFixedSize(20, 20)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._reposition_clear()

    def _reposition_clear(self):
        h = self._edit.height()
        w = self._edit.width()
        bw = self._clear_btn.width()
        bh = self._clear_btn.height()
        self._clear_btn.move(w - bw - 2, (h - bh) // 2)

    def _toggle_clear(self, text: str):
        self._clear_btn.setVisible(bool(text))
        self._reposition_clear()

    def text(self) -> str:
        return self._edit.text()

    def setText(self, text: str):
        self._edit.setText(text)


# ─────────────────────────────────────────────
#  Main Window
# ─────────────────────────────────────────────
class AssetPickerWindow(QtWidgets.QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Character Reference  //  2LOUD")
        self.resize(820, 600)
        self.setStyleSheet(STYLE)

        self.asset_widgets   = []   # all AssetCard instances
        self.selected_assets = []   # currently checked cards

        self._build_ui()
        self._refresh()

    # ── UI construction ──────────────────────
    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setSpacing(6)
        root.setContentsMargins(12, 12, 12, 12)

        # ── Title ────────────────────────────
        title = QtWidgets.QLabel("CHARACTER REFERENCE")
        title.setObjectName("sectionLabel")
        title.setAlignment(QtCore.Qt.AlignCenter)
        tf = title.font()
        tf.setPointSize(14)
        tf.setLetterSpacing(QtGui.QFont.AbsoluteSpacing, 3)
        title.setFont(tf)
        root.addWidget(title)

        # ── Top toolbar ──────────────────────
        toolbar = QtWidgets.QHBoxLayout()
        toolbar.setSpacing(8)

        # Product entry
        prod_lbl = QtWidgets.QLabel("PRODUCT")
        prod_lbl.setObjectName("sectionLabel")
        toolbar.addWidget(prod_lbl)

        self.product_edit = QtWidgets.QLineEdit()
        self.product_edit.setPlaceholderText("rig")
        self.product_edit.setText("rig")
        self.product_edit.setFixedWidth(160)
        self.product_edit.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.product_edit)

        toolbar.addSpacing(16)

        # Search
        search_lbl = QtWidgets.QLabel("SEARCH")
        search_lbl.setObjectName("sectionLabel")
        toolbar.addWidget(search_lbl)

        self.search_bar = SearchBar(placeholder="Filter characters…")
        self.search_bar.setMinimumWidth(200)
        self.search_bar.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.search_bar)

        toolbar.addStretch()

        # Refresh button
        self.refresh_btn = QtWidgets.QPushButton("↺  Refresh")
        self.refresh_btn.setObjectName("toolBtn")
        self.refresh_btn.clicked.connect(self._refresh)
        toolbar.addWidget(self.refresh_btn)

        root.addLayout(toolbar)

        # ── Divider ───────────────────────────
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("color: #3c3c3c;")
        root.addWidget(sep)

        # ── Scroll area → fixed grid ──────────
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        root.addWidget(self.scroll, stretch=1)

        self._content = QtWidgets.QWidget()

        self.grid = QtWidgets.QGridLayout(self._content)
        self.grid.setSpacing(GRID_SPACING)
        self.grid.setContentsMargins(8, 8, 8, 8)
        self.grid.setAlignment(QtCore.Qt.AlignTop | QtCore.Qt.AlignLeft)
        self._content.setLayout(self.grid)
        self.scroll.setWidget(self._content)

        # ── Bottom bar ────────────────────────
        bottom = QtWidgets.QHBoxLayout()

        self.status_label = QtWidgets.QLabel("")
        self.status_label.setObjectName("statusLabel")
        bottom.addWidget(self.status_label)

        bottom.addStretch()

        self.ref_btn = QtWidgets.QPushButton("⬤ IMPORT REFERENCE")
        self.ref_btn.setObjectName("primaryBtn")
        self.ref_btn.setEnabled(False)
        self.ref_btn.clicked.connect(self._accept)
        bottom.addWidget(self.ref_btn)

        root.addLayout(bottom)

    # ── Populate / refresh ────────────────────
    def _refresh(self):
        # Remove all items from the grid
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()

        self.asset_widgets.clear()
        self.selected_assets.clear()
        self._update_status()

        characters = getCharacters()

        for name, data in characters.items():
            img  = findImageByName(name)
            card = AssetCard(img, name, data)
            card.button.clicked.connect(self._make_cb(card))
            self.asset_widgets.append(card)

        self._apply_filters()

    # ── Re-populate grid respecting visibility ─
    def _rebuild_grid(self):
        # Detach all widgets from grid
        while self.grid.count():
            self.grid.takeAt(0)

        col = 0
        row = 0
        for card in self.asset_widgets:
            if card.isVisible():
                self.grid.addWidget(card, row, col)
                col += 1
                if col >= GRID_COLS:
                    col = 0
                    row += 1

    # ── Visibility filters ────────────────────
    def _apply_filters(self):
        search  = self.search_bar.text().lower().strip()
        product = self.product_edit.text().strip()
        plist   = [product] if product else ["asset"]

        for card in self.asset_widgets:
            name_ok = (search in card.name.lower()) if search else True
            prod_ok = assetHasProduct(card._asset_data, plist)
            card.setVisible(name_ok and prod_ok)

        self._rebuild_grid()
        self._update_status()

    # ── Selection callback factory ────────────
    def _make_cb(self, card: AssetCard):
        def cb():
            card.selected = card.button.isChecked()
            if card.selected and card not in self.selected_assets:
                self.selected_assets.append(card)
            elif not card.selected and card in self.selected_assets:
                self.selected_assets.remove(card)
            self._update_status()
        return cb

    # ── Status / button state ─────────────────
    def _update_status(self):
        n_visible  = sum(1 for c in self.asset_widgets if c.isVisible())
        n_selected = len(self.selected_assets)

        parts = [f"{n_visible} character{'s' if n_visible != 1 else ''} shown"]
        if n_selected:
            parts.append(f"{n_selected} selected")

        self.status_label.setText("  ·  ".join(parts))
        self.ref_btn.setEnabled(bool(self.selected_assets)
                                and bool(self.product_edit.text().strip()))

    # ── Reference action ──────────────────────
    def _accept(self):
        product = self.product_edit.text().strip()
        if not product:
            print("[AssetPicker] No product specified.")
            return

        print(f"[AssetPicker] Importing product: {product}")

        for asset in self.selected_assets:
            pth = findMayaMaster(asset._asset_data, asset.name, product)
            print(f"[AssetPicker] Path: {pth}")
            if pth:
                reference_maya_scene(pth)
            else:
                print(f"[AssetPicker] Missing master for: {asset.name}")

        self.selected_assets.clear()
        self.accept()


# ─────────────────────────────────────────────
#  Run
# ─────────────────────────────────────────────
def run():
    win = AssetPickerWindow()
    win.show()
    return win