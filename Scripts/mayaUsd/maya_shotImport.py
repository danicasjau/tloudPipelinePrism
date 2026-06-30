# ///////////////////////////////////////////////////////////////////////////////////////
# maya_shotImport - Maya shot import interface with product browser
# by 2LOUD - Shot selection dialog and USD product import for Maya shot workflows
# ///////////////////////////////////////////////////////////////////////////////////////
import sys
import os
import json
from pathlib import Path
import uuid

sys.path.append(r"C:\Program Files\Prism2\PythonLibs\Python3\PySide")

try:
    from PySide6 import QtWidgets, QtCore, QtGui
    import maya.cmds as cmds
except Exception:
    print("Error: PySide6 or Maya not available")

# Import centralized variables
sys.path.append(r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\Plugins\tloudPipeline\Scripts")
import importlib
import Prism_tloudPipeline_Variables as Prism_tloudPipeline_Variables
importlib.reload(Prism_tloudPipeline_Variables)
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

# ─────────────────────────────────────────────
#  Global Config
# ─────────────────────────────────────────────
SHOT_INFO_PATH  = tVars.shotInfoPath
SHOT_INFO_JSON  = SHOT_INFO_PATH + r"\shotInfo.json"
SHOTS_PATH      = tVars.SHOTS_PATH
EXPORT_PATH     = "export"

# Known product labels — anything found on disk is shown, these get nicer display names
PRODUCT_LABELS  = {
    "camera"    : "Camera",
    "layout"    : "Layout",
    "animation" : "Animation",
    "lighting"  : "Lighting",
    "fx"        : "FX",
    "render"    : "Render",
    "geometry"  : "Geometry",
    "asset"     : "Asset",
}

SHOT_THUMB_W    = 140
SHOT_THUMB_H    = 80

MINIMAL_STYLE = """
QSplitter::handle {
    background: palette(mid);
    width: 2px;
}
QFrame#shotCard {
    border: 2px solid transparent;
    border-radius: 3px;
}
QFrame#shotCard[selected="true"] {
    border: 2px solid palette(highlight);
}
QFrame#shotCard[selected="false"]:hover {
    border: 2px solid palette(shadow);
}
QFrame#shotCard[selected="true"]:hover {
    border: 2px solid palette(highlight);
}
QFrame#productCard {
    border: 1px solid palette(mid);
    border-radius: 3px;
    margin: 1px;
}
"""


# ─────────────────────────────────────────────
#  Data helpers
# ─────────────────────────────────────────────
def getShots():
    """Load all shots from shotInfo.json. Returns {} on error."""
    if not os.path.exists(SHOT_INFO_JSON):
        print(f"[ShotImporter] JSON not found: {SHOT_INFO_JSON}")
        return {}
    try:
        with open(SHOT_INFO_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        shots = data.get("shotRanges", {})
        print(f"[ShotImporter] Loaded {len(shots)} shots from JSON.")
        return shots
    except Exception as e:
        print(f"[ShotImporter] ERROR reading JSON: {e}")
        return {}


def getShotMeta(shot_data, key, default=""):
    """Safe accessor for shot_data['metadata'][key]['value']."""
    try:
        return shot_data["metadata"][key]["value"]
    except (KeyError, TypeError):
        return default


def getShotExportPath(shot_data):
    """Return the absolute export folder for a shot, or None if unresolvable."""
    rel = getShotMeta(shot_data, "path")
    if not rel:
        return None
    return os.path.join(SHOTS_PATH, rel, EXPORT_PATH)


def getAvailableProducts(shot_data):
    """
    Scan the shot's export folder and return a list of product dicts:
        { "name": str, "label": str, "master_path": str, "usd_files": [str] }

    Only products that have a 'master' subfolder are included.
    Falls back to an empty list gracefully.
    """
    export_dir = getShotExportPath(shot_data)
    if not export_dir or not os.path.isdir(export_dir):
        return []

    products = []
    try:
        entries = sorted(os.listdir(export_dir))
    except OSError:
        return []

    for entry in entries:
        product_dir = os.path.join(export_dir, entry)
        if not os.path.isdir(product_dir):
            continue

        master_dir = os.path.join(product_dir, "master")
        if not os.path.isdir(master_dir):
            continue

        # Collect USD files inside master/
        try:
            usd_files = [
                os.path.join(master_dir, f)
                for f in os.listdir(master_dir)
                if f.lower().endswith((".usd", ".usda", ".usdc", ".usdz"))
            ]
        except OSError:
            usd_files = []

        products.append({
            "name"       : entry,
            "label"      : PRODUCT_LABELS.get(entry, entry.capitalize()),
            "master_path": master_dir,
            "usd_files"  : usd_files,
        })

    return products


def findShotThumbnail(shot_name):
    """Return path to preview image or a fallback."""
    candidate = os.path.join(SHOT_INFO_PATH, f"{shot_name}_preview.jpg")
    if os.path.exists(candidate):
        return candidate
    drive    = SHOT_INFO_PATH[:2]
    fallback = os.path.join(drive + "\\", "fallbacks", "noFileBig.jpg")
    return fallback


# ─────────────────────────────────────────────
#  USD loader  (same as asset picker)
# ─────────────────────────────────────────────
def loadUsdIntoMaya(usd_path, node_name=None):
    """
    Create a MayaUSD proxy shape for usd_path.
    Returns the proxy shape node name.
    """
    if not os.path.exists(usd_path):
        print(f"[ShotImporter] File not found: {usd_path}")
        return None

    if not cmds.pluginInfo("mayaUsdPlugin", query=True, loaded=True):
        cmds.loadPlugin("mayaUsdPlugin")

    stem        = node_name or Path(usd_path).stem.lower()
    transform   = cmds.createNode("transform",         name=stem + "_TRANS")
    proxy_shape = cmds.createNode("mayaUsdProxyShape",  name=stem, parent=transform)

    cmds.setAttr(f"{proxy_shape}.filePath",          usd_path, type="string")
    cmds.mayaUsdLayerEditor(proxy_shape, edit=True,  refreshSystemLock=True)
    cmds.setAttr(f"{proxy_shape}.materialMode",      1)
    cmds.setAttr(f"{proxy_shape}.drawRenderPurpose", 1)

    print(f"[ShotImporter] Imported: {usd_path}  →  {proxy_shape}")
    return proxy_shape


def importProduct(product, shot_name):
    """
    Import all USD files found in a product's master folder.
    If there is exactly one USD file, use it. If multiple, import all.
    """
    usd_files = product["usd_files"]

    if not usd_files:
        print(f"[ShotImporter] No USD files in {product['master_path']}")
        return

    for usd_path in usd_files:
        stem = Path(usd_path).stem.lower()
        loadUsdIntoMaya(usd_path, node_name=f"{shot_name}_{stem}")


# ─────────────────────────────────────────────
#  Shot Card  –  left panel thumbnail widget
# ─────────────────────────────────────────────
class ShotCard(QtWidgets.QFrame):
    clicked = QtCore.Signal(object)   # emits self

    def __init__(self, shot_name, shot_data, parent=None):
        super().__init__(parent)
        self.shot_name  = shot_name
        self.shot_data  = shot_data
        self._selected  = False

        self.setObjectName("shotCard")
        self.setProperty("selected", "false")
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFixedHeight(SHOT_THUMB_H + 30)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)

        # Thumbnail
        pixmap      = QtGui.QPixmap(findShotThumbnail(shot_name))
        thumb_label = QtWidgets.QLabel()
        thumb_label.setAlignment(QtCore.Qt.AlignCenter)
        if not pixmap.isNull():
            thumb_label.setPixmap(
                pixmap.scaled(SHOT_THUMB_W, SHOT_THUMB_H,
                              QtCore.Qt.KeepAspectRatio,
                              QtCore.Qt.SmoothTransformation)
            )
        else:
            thumb_label.setText("No Image")
            thumb_label.setAlignment(QtCore.Qt.AlignCenter)
        layout.addWidget(thumb_label)

        # Name label
        seq   = getShotMeta(shot_data, "sequence", "")
        label = QtWidgets.QLabel(f"{seq}  {shot_name}" if seq else shot_name)
        label.setAlignment(QtCore.Qt.AlignCenter)
        label.setWordWrap(True)
        layout.addWidget(label)

        self.setToolTip(
            f"Shot: {shot_name}\n"
            f"Sequence: {getShotMeta(shot_data, 'sequence', 'N/A')}\n"
            f"Frame range: {getShotMeta(shot_data, 'frame_start', '?')}"
            f" – {getShotMeta(shot_data, 'frame_end', '?')}"
        )

    def setSelected(self, value: bool):
        self._selected = value
        self.setProperty("selected", "true" if value else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.clicked.emit(self)
        super().mousePressEvent(event)


# ─────────────────────────────────────────────
#  Product Row  –  right panel per-product widget
# ─────────────────────────────────────────────
class ProductRow(QtWidgets.QFrame):
    def __init__(self, product, parent=None):
        super().__init__(parent)
        self.product = product
        self.setObjectName("productCard")

        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(8, 6, 8, 6)
        row.setSpacing(10)

        # Checkbox + label
        self.checkbox = QtWidgets.QCheckBox(product["label"])
        self.checkbox.setChecked(True)  # default: all products selected
        font = self.checkbox.font()
        font.setPointSize(10)
        self.checkbox.setFont(font)
        row.addWidget(self.checkbox)

        row.addStretch()

        # USD file count badge
        n     = len(product["usd_files"])
        badge = QtWidgets.QLabel(f"{n} USD file{'s' if n != 1 else ''}")
        badge.setStyleSheet("color: palette(shadow); font-size: 8pt;")
        row.addWidget(badge)

        # Open folder button
        open_btn = QtWidgets.QPushButton("📂")
        open_btn.setFlat(True)
        open_btn.setFixedSize(26, 26)
        open_btn.setToolTip(f"Open: {product['master_path']}")
        open_btn.clicked.connect(lambda: self._open_folder())
        row.addWidget(open_btn)

        # Dim if no USD files
        if n == 0:
            self.checkbox.setEnabled(False)
            self.checkbox.setChecked(False)
            badge.setText("No USD files")

    def is_checked(self):
        return self.checkbox.isChecked()

    def _open_folder(self):
        path = self.product["master_path"]
        if os.path.isdir(path):
            os.startfile(path)


# ─────────────────────────────────────────────
#  Main Dialog
# ─────────────────────────────────────────────
class ShotImporterWindow(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("2LOUD - SHOT IMPORTER")
        self.resize(860, 580)
        self.setStyleSheet(MINIMAL_STYLE)

        self._shot_cards     = []       # all ShotCard widgets
        self._selected_card  = None     # currently highlighted card
        self._product_rows   = []       # current ProductRow widgets

        self._build_ui()
        self._refresh()

    # ─── UI ────────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Title
        title = QtWidgets.QLabel("2LOUD - SHOT IMPORTER")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size: 15px; font-weight: bold; padding: 4px;")
        root.addWidget(title)

        # ── Top controls ──────────────────────────────────────────────
        ctrl = QtWidgets.QHBoxLayout()
        ctrl.setSpacing(6)

        ctrl.addWidget(QtWidgets.QLabel("Search:"))
        self.search_bar = QtWidgets.QLineEdit()
        self.search_bar.setPlaceholderText("filter shots…")
        self.search_bar.setFixedWidth(180)
        self.search_bar.textChanged.connect(self._apply_search)
        ctrl.addWidget(self.search_bar)

        ctrl.addStretch()

        self.count_label = QtWidgets.QLabel("")
        ctrl.addWidget(self.count_label)

        refresh_btn = QtWidgets.QPushButton("↺ Refresh")
        refresh_btn.setFixedWidth(72)
        refresh_btn.setToolTip("Reload shot list from disk")
        refresh_btn.clicked.connect(self._refresh)
        ctrl.addWidget(refresh_btn)

        root.addLayout(ctrl)

        # ── Splitter: left = shots, right = products ──────────────────
        splitter = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        splitter.setHandleWidth(4)
        root.addWidget(splitter, stretch=1)

        # Left panel
        left_widget = QtWidgets.QWidget()
        left_layout = QtWidgets.QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(4)

        left_header = QtWidgets.QLabel("SHOTS")
        left_header.setStyleSheet("font-weight: bold; font-size: 10pt; padding: 2px 4px;")
        left_layout.addWidget(left_header)

        self.shot_scroll = QtWidgets.QScrollArea()
        self.shot_scroll.setWidgetResizable(True)
        self.shot_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        left_layout.addWidget(self.shot_scroll)

        self._shots_container = QtWidgets.QWidget()
        self._shots_layout    = QtWidgets.QVBoxLayout(self._shots_container)
        self._shots_layout.setContentsMargins(4, 4, 4, 4)
        self._shots_layout.setSpacing(6)
        self._shots_layout.addStretch()   # push cards to top
        self.shot_scroll.setWidget(self._shots_container)

        splitter.addWidget(left_widget)

        # Right panel
        right_widget = QtWidgets.QWidget()
        right_layout = QtWidgets.QVBoxLayout(right_widget)
        right_layout.setContentsMargins(4, 0, 0, 0)
        right_layout.setSpacing(6)

        right_header = QtWidgets.QLabel("PRODUCTS")
        right_header.setStyleSheet("font-weight: bold; font-size: 10pt; padding: 2px 4px;")
        right_layout.addWidget(right_header)

        # Shot info bar (shown when a shot is selected)
        self.shot_info_label = QtWidgets.QLabel("← Select a shot")
        self.shot_info_label.setStyleSheet("color: palette(shadow); padding: 2px 4px;")
        right_layout.addWidget(self.shot_info_label)

        # Products scroll area
        self.product_scroll = QtWidgets.QScrollArea()
        self.product_scroll.setWidgetResizable(True)
        right_layout.addWidget(self.product_scroll, stretch=1)

        self._products_container = QtWidgets.QWidget()
        self._products_layout    = QtWidgets.QVBoxLayout(self._products_container)
        self._products_layout.setContentsMargins(4, 4, 4, 4)
        self._products_layout.setSpacing(4)
        self._products_layout.addStretch()
        self.product_scroll.setWidget(self._products_container)

        # Select all / none
        sel_row = QtWidgets.QHBoxLayout()
        self.select_all_btn  = QtWidgets.QPushButton("Select All")
        self.select_none_btn = QtWidgets.QPushButton("Select None")
        self.select_all_btn.clicked.connect(lambda: self._set_all_products(True))
        self.select_none_btn.clicked.connect(lambda: self._set_all_products(False))
        self.select_all_btn.setEnabled(False)
        self.select_none_btn.setEnabled(False)
        sel_row.addWidget(self.select_all_btn)
        sel_row.addWidget(self.select_none_btn)
        sel_row.addStretch()
        right_layout.addLayout(sel_row)

        splitter.addWidget(right_widget)
        splitter.setSizes([280, 560])

        # ── Bottom buttons ────────────────────────────────────────────
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()

        self.import_btn = QtWidgets.QPushButton("Import Selected Products")
        self.import_btn.setDefault(True)
        self.import_btn.setEnabled(False)
        self.import_btn.clicked.connect(self._import)
        btns.addWidget(self.import_btn)

        cancel_btn = QtWidgets.QPushButton("Close")
        cancel_btn.clicked.connect(self.reject)
        btns.addWidget(cancel_btn)

        root.addLayout(btns)

    # ─── Refresh: reload JSON, rebuild shot cards ─────────────────────
    def _refresh(self):
        print("[ShotImporter] Refreshing…")
        self._selected_card = None
        self._clear_products()

        # Remove old cards (everything except the trailing stretch)
        while self._shots_layout.count() > 1:
            item = self._shots_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._shot_cards.clear()

        shots = getShots()
        if not shots:
            self.count_label.setText("No shots loaded — check JSON path")
            return

        for shot_name, shot_data in shots.items():
            card = ShotCard(shot_name, shot_data)
            card.clicked.connect(self._on_shot_selected)
            self._shot_cards.append(card)
            # insert before the trailing stretch
            self._shots_layout.insertWidget(self._shots_layout.count() - 1, card)

        self.count_label.setText(f"{len(self._shot_cards)} shots")
        print(f"[ShotImporter] {len(self._shot_cards)} shot cards built.")

    # ─── Search ───────────────────────────────────────────────────────
    def _apply_search(self):
        text = self.search_bar.text().lower().strip()
        visible = 0
        for card in self._shot_cards:
            seq    = getShotMeta(card.shot_data, "sequence", "").lower()
            match  = (not text) or (text in card.shot_name.lower()) or (text in seq)
            card.setVisible(match)
            if match:
                visible += 1
        total = len(self._shot_cards)
        self.count_label.setText(f"{visible} / {total} shots")

    # ─── Shot selection → populate products ───────────────────────────
    def _on_shot_selected(self, card: ShotCard):
        # Ensure only one shot card is selected at a time.
        for shot_card in self._shot_cards:
            shot_card.setSelected(shot_card is card)

        self._selected_card = card

        shot_name = card.shot_name
        shot_data = card.shot_data

        # Update info bar
        seq   = getShotMeta(shot_data, "sequence",    "N/A")
        fs    = getShotMeta(shot_data, "frame_start", "?")
        fe    = getShotMeta(shot_data, "frame_end",   "?")
        self.shot_info_label.setText(
            f"Shot: <b>{shot_name}</b>   Seq: {seq}   Frames: {fs} – {fe}"
        )

        # Discover products from disk
        products = getAvailableProducts(shot_data)
        self._populate_products(products)
        self.import_btn.setEnabled(bool(products))

    # ─── Populate product rows ────────────────────────────────────────
    def _populate_products(self, products):
        self._clear_products()

        if not products:
            placeholder = QtWidgets.QLabel("No exported products found for this shot.")
            placeholder.setStyleSheet("color: palette(shadow); padding: 8px;")
            self._products_layout.insertWidget(0, placeholder)
            self.select_all_btn.setEnabled(False)
            self.select_none_btn.setEnabled(False)
            return

        for i, product in enumerate(products):
            row = ProductRow(product)
            self._product_rows.append(row)
            self._products_layout.insertWidget(i, row)

        self.select_all_btn.setEnabled(True)
        self.select_none_btn.setEnabled(True)

    def _clear_products(self):
        self._product_rows.clear()
        # Remove everything except the trailing stretch
        while self._products_layout.count() > 1:
            item = self._products_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _set_all_products(self, checked: bool):
        for row in self._product_rows:
            if row.product["usd_files"]:   # only toggle rows that have files
                row.checkbox.setChecked(checked)

    # ─── Import ───────────────────────────────────────────────────────
    def _import(self):
        if not self._selected_card:
            return

        shot_name = self._selected_card.shot_name
        checked   = [row for row in self._product_rows if row.is_checked()]

        if not checked:
            QtWidgets.QMessageBox.information(
                self, "Nothing selected",
                "Tick at least one product to import."
            )
            return

        # Disable immediately — prevents double-clicking during import
        self.import_btn.setEnabled(False)
        self.import_btn.setText("Importing…")

        print(f"[ShotImporter] Importing {len(checked)} product(s) for '{shot_name}'…")
        errors = []
        for row in checked:
            try:
                importProduct(row.product, shot_name)
            except Exception as e:
                msg = f"{row.product['label']}: {e}"
                print(f"[ShotImporter] ERROR — {msg}")
                errors.append(msg)

        if errors:
            QtWidgets.QMessageBox.warning(
                self, "Import errors",
                "Some products failed to import:\n\n" + "\n".join(errors)
            )
        else:
            print(f"[ShotImporter] Done.")

        # Close regardless — one shot per open session
        super().accept()


# ─────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────
def run():
    print("[ShotImporter] Launching…")
    win = ShotImporterWindow()
    win.show()
    return win

run()