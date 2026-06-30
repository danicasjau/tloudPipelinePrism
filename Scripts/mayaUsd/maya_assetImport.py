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


# ─────────────────────────────────────────────
#  Global Config
# ─────────────────────────────────────────────
ASSET_INFO_PATH = r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\Assetinfo"
ASSET_INFO_JSON = ASSET_INFO_PATH + r"\assetInfo.json"
PROJECT_PATH    = r"P:\VFX_Project_30\2LOUD\Spotlight\03_Production\Assets"
EXPORT_PATH     = "export"

ASSET_TYPES     = ["ALL", "ASSET_STATIC", "ASSET_DYNAMIC", "CHARACTER", "ENVIRONMENT"]
PRODUCT_TYPES   = ["asset", "geometry", "environment", "sceneassembly", "custom"]

ICON_SIZE_MIN   = 64
ICON_SIZE_MAX   = 180
ICON_SIZE_DEF   = 96

# Only the minimal overrides needed — everything else is Maya's native palette
MINIMAL_STYLE = """
QPushButton[assetBtn="true"] {
    border: 2px solid transparent;
    padding: 0px;
    margin: 0px;
}
QPushButton[assetBtn="true"]:hover {
    border: 2px solid palette(highlight);
}
QPushButton[assetBtn="true"]:checked {
    border: 3px solid palette(highlight);
}
"""


# ─────────────────────────────────────────────
#  Session ID
# ─────────────────────────────────────────────
def get_maya_session_id():
    if not cmds.optionVar(exists="MayaSessionID"):
        cmds.optionVar(stringValue=("MayaSessionID", str(uuid.uuid4())))
    return cmds.optionVar(q="MayaSessionID")


# ─────────────────────────────────────────────
#  Data helpers
# ─────────────────────────────────────────────
def getAssets():
    """Load all assets from JSON. Returns {} on any error and prints reason."""
    if not os.path.exists(ASSET_INFO_JSON):
        print(f"[AssetPicker] JSON not found: {ASSET_INFO_JSON}")
        return {}
    try:
        with open(ASSET_INFO_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
        assets = data.get("assets", {})
        print(f"[AssetPicker] Loaded {len(assets)} assets from JSON.")
        return assets
    except Exception as e:
        print(f"[AssetPicker] ERROR reading JSON: {e}")
        return {}


def getAssetType(asset_data):
    try:
        return asset_data["metadata"]["asset_type"]["value"]
    except (KeyError, TypeError):
        return ""


def assetHasProduct(asset_data, product_list):
    """
    Return True if the asset exports at least one product from product_list.

    IMPORTANT: if the export folder is simply missing (common in dev / partial
    pipelines), we return True so the asset is still shown — it is only hidden
    when the folder *exists* but none of the requested products are there.
    """
    try:
        rel_path   = asset_data["metadata"]["path"]["value"]
        exportpath = os.path.join(PROJECT_PATH, rel_path, EXPORT_PATH)
    except (KeyError, TypeError):
        return True   # no path metadata → don't hide

    if not os.path.exists(exportpath):
        return True   # folder absent → don't hide

    # folder exists: check each product
    for product in product_list:
        master = os.path.join(exportpath, product, "master", "versioninfo.json")
        if os.path.exists(master):
            return True

    return False   # folder present but none of the products are published


def findImageByName(name):
    candidate = os.path.join(ASSET_INFO_PATH, f"{name}_preview.jpg")
    if os.path.exists(candidate):
        return candidate
    drive    = ASSET_INFO_PATH[:2]          # e.g. "P:"
    fallback = os.path.join(drive + "\\", "fallbacks", "noFileBig.jpg")
    return fallback


def findAssetPrecise(asset_data, asset_name, import_type):
    """
    Resolve the USD file path directly from metadata — no directory walking.

    Expected on-disk layout:
        PROJECT_PATH / <metadata.path> / export / <import_type> / master /
            <asset_name>_<import_type>_master.<ext>

    Returns the full path string if the file exists, else None.
    """
    fmt = "usda" if import_type == "asset" or import_type == "environment" else "usd"

    try:
        rel_path = asset_data["metadata"]["path"]["value"]
    except (KeyError, TypeError):
        print(f"[AssetPicker] ERROR: no 'path' metadata for '{asset_name}'")
        return None

    target_file = f"{asset_name}_{import_type}_master.{fmt}"
    full_path   = os.path.join(
        PROJECT_PATH, rel_path, EXPORT_PATH, import_type, "master", target_file
    )

    print(f"[AssetPicker] Resolved path: {full_path}")

    if os.path.exists(full_path):
        return full_path

    print(f"[AssetPicker] File not found at resolved path: {full_path}")
    return None


# ─────────────────────────────────────────────
#  USD loader
# ─────────────────────────────────────────────
def load_usd_asset_with_layer_editor(usd_path):
    name = Path(usd_path).stem.lower()
    if not cmds.pluginInfo("mayaUsdPlugin", query=True, loaded=True):
        cmds.loadPlugin("mayaUsdPlugin")

    transform   = cmds.createNode("transform",         name=name + "_TRANS")
    proxy_shape = cmds.createNode("mayaUsdProxyShape",  name=name, parent=transform)

    cmds.setAttr(f"{proxy_shape}.filePath",          usd_path, type="string")
    cmds.mayaUsdLayerEditor(proxy_shape, edit=True,  refreshSystemLock=True)
    cmds.setAttr(f"{transform}.scale", 10, 10, 10, type="double3")
    cmds.setAttr(f"{proxy_shape}.materialMode",      1)
    cmds.setAttr(f"{proxy_shape}.drawRenderPurpose", 1)
    return proxy_shape


# ─────────────────────────────────────────────
#  AssetImageIcon  –  single card
# ─────────────────────────────────────────────
class AssetImageIcon(QtWidgets.QWidget):
    def __init__(self, image_path, name, asset_data, icon_size=ICON_SIZE_DEF):
        super().__init__()

        self.name        = name
        self.selected    = False
        self._asset_data = asset_data
        self._asset_type = getAssetType(asset_data)

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)

        # Button
        self.button = QtWidgets.QPushButton()
        self.button.setProperty("assetBtn", True)
        self.button.setCheckable(True)
        self.button.setFlat(True)

        self._pixmap = QtGui.QPixmap(image_path)   # null pixmap is fine
        self._apply_icon_size(icon_size)

        # Label
        self.label = QtWidgets.QLabel(name)
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setWordWrap(True)

        layout.addWidget(self.button, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.label)

        self.button.setToolTip(
            f"Name: {name}\nType: {self._asset_type or 'N/A'}"
        )

    def _apply_icon_size(self, size):
        self._icon_sz = size
        self.button.setFixedSize(size, size)
        icon = QtGui.QIcon(self._pixmap) if not self._pixmap.isNull() else QtGui.QIcon()
        self.button.setIcon(icon)
        self.button.setIconSize(QtCore.QSize(size - 4, size - 4))

    def set_icon_size(self, size):
        self._apply_icon_size(size)
        self.updateGeometry()


# ─────────────────────────────────────────────
#  FlowLayout  –  wrapping, centered rows,
#                 respects widget visibility
# ─────────────────────────────────────────────
class FlowLayout(QtWidgets.QLayout):
    def __init__(self, parent=None, spacing=10):
        super().__init__(parent)
        self.itemList = []
        self.setSpacing(spacing)

    def addItem(self, item):       self.itemList.append(item)
    def count(self):               return len(self.itemList)
    def expandingDirections(self): return QtCore.Qt.Orientations(0)
    def hasHeightForWidth(self):   return True
    def heightForWidth(self, w):   return self._layout(QtCore.QRect(0, 0, w, 0), test=True)
    def sizeHint(self):            return self.minimumSize()

    def itemAt(self, i):
        return self.itemList[i] if 0 <= i < len(self.itemList) else None

    def takeAt(self, i):
        return self.itemList.pop(i) if 0 <= i < len(self.itemList) else None

    def removeWidget(self, widget):
        for i, item in enumerate(self.itemList):
            if item.widget() is widget:
                self.itemList.pop(i)
                return

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._layout(rect, test=False)

    def minimumSize(self):
        size = QtCore.QSize()
        for it in self.itemList:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())

    def _layout(self, rect, test=False):
        m   = self.contentsMargins()
        eff = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        sp  = self.spacing()

        visible = [it for it in self.itemList
                   if it.widget() is None or it.widget().isVisible()]

        rows, row, rw = [], [], 0
        for it in visible:
            w = it.sizeHint().width()
            if row and rw + w + sp > eff.width():
                rows.append((row, rw - sp))
                row, rw = [], 0
            row.append(it)
            rw += w + sp
        if row:
            rows.append((row, rw - sp))

        y = eff.y()
        for row, rw in rows:
            x      = eff.x() + max(0, (eff.width() - rw) // 2)
            line_h = 0
            for it in row:
                if not test:
                    it.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), it.sizeHint()))
                x     += it.sizeHint().width() + sp
                line_h = max(line_h, it.sizeHint().height())
            y += line_h + sp

        return y - rect.y()


# ─────────────────────────────────────────────
#  Main Dialog
# ─────────────────────────────────────────────
class AssetPickerWindow(QtWidgets.QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("2LOUD ASSET IMPORTER - v2.0.1")
        self.resize(680, 520)
        self.setStyleSheet(MINIMAL_STYLE)

        self._icon_size      = ICON_SIZE_DEF
        self.asset_widgets   = []
        self.selected_assets = []

        self._build_ui()
        self._refresh()   # initial load

    # ─── UI ───────────────────────────────────────────────────────────
    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(6)

        # Title
        title = QtWidgets.QLabel("2LOUD - ASSET IMPORT")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size: 15px; font-weight: bold; padding: 4px;")
        root.addWidget(title)

        # ── Controls row ──────────────────────────────────────────────
        ctrl = QtWidgets.QHBoxLayout()
        ctrl.setSpacing(6)

        ctrl.addWidget(QtWidgets.QLabel("Asset Type:"))
        self.asset_type_combo = QtWidgets.QComboBox()
        self.asset_type_combo.addItems(ASSET_TYPES)
        self.asset_type_combo.currentTextChanged.connect(self._apply_filters)
        ctrl.addWidget(self.asset_type_combo)

        ctrl.addSpacing(8)

        ctrl.addWidget(QtWidgets.QLabel("Product:"))
        self.import_type_combo = QtWidgets.QComboBox()
        self.import_type_combo.addItems(PRODUCT_TYPES)
        self.import_type_combo.currentTextChanged.connect(self._on_import_type_changed)
        ctrl.addWidget(self.import_type_combo)

        self.custom_import_edit = QtWidgets.QLineEdit()
        self.custom_import_edit.setPlaceholderText("product name…")
        self.custom_import_edit.setFixedWidth(110)
        self.custom_import_edit.setVisible(False)
        self.custom_import_edit.textChanged.connect(self._apply_filters)
        ctrl.addWidget(self.custom_import_edit)

        ctrl.addStretch()

        ctrl.addWidget(QtWidgets.QLabel("Search:"))
        self.search_bar = QtWidgets.QLineEdit()
        self.search_bar.setPlaceholderText("filter by name…")
        self.search_bar.setFixedWidth(180)
        self.search_bar.textChanged.connect(self._apply_filters)
        ctrl.addWidget(self.search_bar)

        self.refresh_btn = QtWidgets.QPushButton("↺ Refresh")
        self.refresh_btn.setFixedWidth(72)
        self.refresh_btn.setToolTip("Reload asset list from disk")
        self.refresh_btn.clicked.connect(self._refresh)
        ctrl.addWidget(self.refresh_btn)

        root.addLayout(ctrl)

        # ── Slider row ────────────────────────────────────────────────
        slider_row = QtWidgets.QHBoxLayout()
        slider_row.setSpacing(6)

        slider_row.addWidget(QtWidgets.QLabel("Grid Size:"))

        self.size_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.size_slider.setRange(ICON_SIZE_MIN, ICON_SIZE_MAX)
        self.size_slider.setValue(ICON_SIZE_DEF)
        self.size_slider.setFixedWidth(130)
        self.size_slider.valueChanged.connect(self._on_size_changed)
        slider_row.addWidget(self.size_slider)

        self.size_label = QtWidgets.QLabel(f"{ICON_SIZE_DEF}px")
        self.size_label.setFixedWidth(34)
        slider_row.addWidget(self.size_label)

        slider_row.addStretch()

        self.count_label = QtWidgets.QLabel("No assets loaded")
        slider_row.addWidget(self.count_label)

        root.addLayout(slider_row)

        # ── Scroll area ───────────────────────────────────────────────
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        root.addWidget(self.scroll)

        self._content = QtWidgets.QWidget()
        self.flow_layout = FlowLayout(self._content, spacing=12)
        self._content.setLayout(self.flow_layout)
        self.scroll.setWidget(self._content)

        # ── Bottom buttons ────────────────────────────────────────────
        btns = QtWidgets.QHBoxLayout()
        btns.addStretch()

        accept_btn = QtWidgets.QPushButton("Import Selected")
        accept_btn.setDefault(True)
        accept_btn.clicked.connect(self._accept)
        btns.addWidget(accept_btn)

        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self._reject)
        btns.addWidget(cancel_btn)

        root.addLayout(btns)

    # ─── Refresh: reload JSON and rebuild all widgets ─────────────────
    def _refresh(self):
        print("[AssetPicker] Refreshing…")
        self.selected_assets.clear()

        # Tear down old widgets
        for widget in self.asset_widgets:
            self.flow_layout.removeWidget(widget)
            widget.setParent(None)
            widget.deleteLater()
        self.asset_widgets.clear()

        assets = getAssets()
        if not assets:
            self.count_label.setText("No assets loaded — check JSON path")
            return

        for asset_name, asset_data in assets.items():
            img_path = findImageByName(asset_name)
            widget   = AssetImageIcon(img_path, asset_name, asset_data, self._icon_size)
            widget.button.clicked.connect(self._make_callback(widget))

            self.asset_widgets.append(widget)
            self.flow_layout.addWidget(widget)

        print(f"[AssetPicker] {len(self.asset_widgets)} widgets built.")
        self._apply_filters()

    # ─── Filter ───────────────────────────────────────────────────────
    def _apply_filters(self):
        search_text  = self.search_bar.text().lower().strip()
        asset_type   = self.asset_type_combo.currentText()
        import_type  = self._get_import_type()
        product_list = [import_type] if import_type else ["asset"]

        visible = 0
        for widget in self.asset_widgets:
            name_ok    = (not search_text) or (search_text in widget.name.lower())
            type_ok    = (asset_type == "ALL") or (widget._asset_type == asset_type)
            product_ok = assetHasProduct(widget._asset_data, product_list)

            show = name_ok and type_ok and product_ok
            widget.setVisible(show)
            if show:
                visible += 1

        total = len(self.asset_widgets)
        self.count_label.setText(f"{visible} / {total} assets")

        # Force the FlowLayout to recompute with updated visibility
        self._content.updateGeometry()
        self.flow_layout.invalidate()
        self.flow_layout.activate()

    # ─── Callbacks ────────────────────────────────────────────────────
    def _on_import_type_changed(self, value: str):
        self.custom_import_edit.setVisible(value == "custom")
        self._apply_filters()

    def _get_import_type(self) -> str:
        if self.import_type_combo.currentText() == "custom":
            return self.custom_import_edit.text().strip()
        return self.import_type_combo.currentText()

    def _on_size_changed(self, value: int):
        self._icon_size = value
        self.size_label.setText(f"{value}px")
        for w in self.asset_widgets:
            w.set_icon_size(value)
        self._content.updateGeometry()
        self.flow_layout.invalidate()
        self.flow_layout.activate()

    def _make_callback(self, widget: AssetImageIcon):
        def callback():
            widget.selected = not widget.selected
            widget.button.setChecked(widget.selected)
            if widget.selected:
                if widget not in self.selected_assets:
                    self.selected_assets.append(widget)
            else:
                if widget in self.selected_assets:
                    self.selected_assets.remove(widget)
        return callback

    def _accept(self):
        import_type = self._get_import_type()
        for asset in self.selected_assets:
            try:
                pth = findAssetPrecise(asset._asset_data, asset.name, import_type)
                if pth:
                    load_usd_asset_with_layer_editor(pth)
                else:
                    print(f"[AssetPicker] File not found for: {asset.name}")
            except Exception as e:
                print(f"[AssetPicker] Error importing {asset.name}: {e}")
        self.selected_assets.clear()
        super().accept()

    def _reject(self):
        super().reject()


# ─────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────
def run():
    print("[AssetPicker] Launching…")
    win = AssetPickerWindow()
    win.show()
    return win

