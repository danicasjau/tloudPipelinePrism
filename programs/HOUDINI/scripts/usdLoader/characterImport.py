import sys
import os
import json
import subprocess

# ///////////////////////////////////////////////////////////////////////////////////////
# characterImport - Houdini character import interface with USD browser
# by 2LOUD - Specialized asset import for character assets with preview support
# ///////////////////////////////////////////////////////////////////////////////////////
try:
    from PySide6 import QtWidgets, QtCore, QtGui
    from PySide6.QtWidgets import QApplication
except ImportError:
    from PySide2 import QtWidgets, QtCore, QtGui
    from PySide2.QtWidgets import QApplication

try:
    import hou
    import loputils
except ImportError:
    hou = None
    print("Warning: hou module not found — running outside Houdini")

# ─────────────────────────── Global Config ───────────────────────────
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

# ─────────────────────────── Global Config ───────────────────────────

ASSET_INFO_PATH = tVars.assetInfoPath
ASSET_INFO_JSON = ASSET_INFO_PATH + r"\assetInfo.json"
PROJECT_PATH    = tVars.ASSETS_PATH


ASSET_TYPES = ["All", "Character", "Prop", "Environment", "Vehicle", "FX", "Other"]

TYPE_COLORS = {
    "Character":   "#42f5b6",
    "Prop":        "#f5a642",
    "Environment": "#42b0f5",
    "Vehicle":     "#f542a7",
    "FX":          "#c0f542",
    "Other":       None,
}

METHOD_REFERENCE    = "USD Reference"
METHOD_SUBLAYER     = "Sublayer"
METHOD_ASTREFERENCE = "Asset Reference"

USD_EXTENSIONS = {".usda", ".usdc", ".usd", ".usdz"}

# ──────────────────────────── Data Helpers ───────────────────────────

def getAssets():
    with open(ASSET_INFO_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data["assets"]

def findImageByName(name):
    path = os.path.join(ASSET_INFO_PATH, f"{name}_preview.jpg")
    if os.path.exists(path):
        return path
    return os.path.join(ASSET_INFO_PATH, r"fallbacks\noFileBig.jpg")

def findAssetWalk(assetName):
    target = f"{assetName}_asset_master.usda"
    for root, dirs, files in os.walk(PROJECT_PATH):
        if target in files:
            return os.path.join(root, target)
    return None

def revealInExplorer(path):
    if path and os.path.exists(path):
        subprocess.Popen(f'explorer /select,"{path}"')
    elif path:
        folder = os.path.dirname(path)
        if os.path.exists(folder):
            subprocess.Popen(f'explorer "{folder}"')


# ────────────────── Filesystem Folder Scanner ────────────────────────

def _folder_looks_like_asset(folder_path):
    """
    An *asset* folder contains at least one file (any kind).
    A *category* folder contains only sub-directories (no files at root level).
    """
    try:
        entries = list(os.scandir(folder_path))
    except PermissionError:
        return False
    if not entries:
        return False
    for e in entries:
        if e.is_file():
            return True
    return False


def scan_folder_structure(root_path):
    """
    Walk root_path up to 3 levels deep and return a list of category dicts:

        {
            'name':     str   – display name (folder name)
            'path':     str   – absolute path to the category folder
            'assets': [ {'name': str, 'path': str}, ... ]
        }

    Detection rules
    ───────────────
    Starting from root_path, walk each top-level sub-directory:

      • If the sub-dir contains only child folders → it is a **category**.
        Recurse into its children:
          – children that contain files → **asset folders**
          – children that contain only folders → nested category (recurse one
            more level: grandchildren that contain files → asset folders)

      • If the sub-dir itself contains files → treat it as a top-level asset
        and group it under an implicit "Root" category (rare edge-case).

    Returns only categories that have at least one asset.
    """
    result = []

    try:
        top_entries = sorted(os.scandir(root_path), key=lambda e: e.name.lower())
    except PermissionError:
        return result

    implicit_root_assets = []   # top-level asset folders (edge case)

    for top in top_entries:
        if not top.is_dir():
            continue

        # Top-level folder that already looks like an asset
        if _folder_looks_like_asset(top.path):
            implicit_root_assets.append({'name': top.name, 'path': top.path})
            continue

        # Category folder — collect asset children
        assets = _collect_assets_recursive(top.path, depth=2)

        if assets:
            result.append({
                'name':   top.name,
                'path':   top.path,
                'assets': assets,
            })

    if implicit_root_assets:
        result.insert(0, {
            'name':   os.path.basename(root_path),
            'path':   root_path,
            'assets': implicit_root_assets,
        })

    return result


def _collect_assets_recursive(folder_path, depth):
    """
    Recursively collect asset folders inside *folder_path*.
    *depth* controls how many more levels we descend through pure-category folders.
    """
    assets = []
    try:
        entries = sorted(os.scandir(folder_path), key=lambda e: e.name.lower())
    except PermissionError:
        return assets

    for e in entries:
        if not e.is_dir():
            continue
        if _folder_looks_like_asset(e.path):
            assets.append({'name': e.name, 'path': e.path})
        elif depth > 1:
            # Sub-category — go one level deeper
            assets.extend(_collect_assets_recursive(e.path, depth - 1))

    return assets


# ─────────────────── USD file finder (per asset folder) ──────────────

def find_master_usd_in_folder(folder_path, asset_name=None):
    """
    Locate the best USD file inside an asset folder.
    Priority:
      1. <asset_name>_asset_master.usda  (canonical name)
      2. Any *_master.usda in the root
      3. Any .usda/.usd* in the root
      4. Recurse one sub-level for any USD file
    """
    if asset_name:
        candidate = os.path.join(folder_path, f"{asset_name}_asset_master.usda")
        if os.path.exists(candidate):
            return candidate

    try:
        entries = list(os.scandir(folder_path))
    except PermissionError:
        return None

    usd_files = [e.path for e in entries
                 if e.is_file()
                 and os.path.splitext(e.name)[1].lower() in USD_EXTENSIONS]
    if usd_files:
        masters = [p for p in usd_files if "_master" in os.path.basename(p).lower()]
        return masters[0] if masters else usd_files[0]

    for e in entries:
        if e.is_dir():
            try:
                sub = [s.path for s in os.scandir(e.path)
                       if s.is_file()
                       and os.path.splitext(s.name)[1].lower() in USD_EXTENSIONS]
                if sub:
                    masters = [p for p in sub if "_master" in os.path.basename(p).lower()]
                    return masters[0] if masters else sub[0]
            except PermissionError:
                continue
    return None


# ─────────────────────── Houdini LOP Import ──────────────────────────

def _get_lop_network():
    if hou is None:
        raise RuntimeError("Houdini (hou) is not available.")
    for pane in hou.ui.paneTabs():
        if pane.type() == hou.paneTabType.NetworkEditor:
            pwd = pane.pwd()
            if pwd and pwd.childTypeCategory() == hou.lopNodeTypeCategory():
                return pwd
    stage = hou.node("/stage")
    if stage is None:
        stage = hou.node("/").createNode("lopnet", "stage")
    return stage

def _safe_name(asset_name):
    return asset_name.replace(" ", "_").replace("-", "_")

def import_as_usd_reference(usd_path, asset_name, lop_net=None):
    if hou is None:
        raise RuntimeError("hou not available")
    net  = lop_net or _get_lop_network()
    name = _safe_name(asset_name)
    node = net.createNode("reference", f"ref_{name}")
    node.parm("filepath").set(usd_path)
    node.parm("primpath").set(f"/asset/{name}")
    outputs = [n for n in net.children() if n != node and n.outputs() == ()]
    if outputs:
        node.setInput(0, outputs[-1])
    node.moveToGoodPosition()
    node.setDisplayFlag(True)
    return node

def import_as_sublayer(usd_path, asset_name, lop_net=None):
    if hou is None:
        raise RuntimeError("hou not available")
    net  = lop_net or _get_lop_network()
    name = _safe_name(asset_name)
    node = net.createNode("sublayer", f"sub_{name}")
    node.parm("files").set(1)
    node.parm("filepath").set(usd_path)
    outputs = [n for n in net.children() if n != node and n.outputs() == ()]
    if outputs:
        node.setInput(0, outputs[-1])
    node.moveToGoodPosition()
    node.setDisplayFlag(True)
    return node

def import_as_assetreference(usd_path, asset_name, lop_net=None):
    if hou is None:
        raise RuntimeError("hou not available")
    net  = lop_net or _get_lop_network()
    name = _safe_name(asset_name)
    node = net.createNode("assetreference", f"ref_{name}")
    node.parm("filepath").set(usd_path)
    node.parm("primpath").set(f"/asset/{name}")
    outputs = [n for n in net.children() if n != node and n.outputs() == ()]
    if outputs:
        node.setInput(0, outputs[-1])
    node.moveToGoodPosition()
    node.setDisplayFlag(True)
    return node

def import_asset(usd_path, asset_name, method=METHOD_REFERENCE, lop_net=None):
    if method == METHOD_SUBLAYER:
        return import_as_sublayer(usd_path, asset_name, lop_net)
    elif method == METHOD_ASTREFERENCE:
        return import_as_assetreference(usd_path, asset_name, lop_net)
    else:
        return import_as_usd_reference(usd_path, asset_name, lop_net)


# ────────────────────────── Drag Source Button ───────────────────────

class DraggableButton(QtWidgets.QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag_start = None
        self.asset_path  = None

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._drag_start = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (event.buttons() & QtCore.Qt.LeftButton) or self._drag_start is None:
            return
        if (event.pos() - self._drag_start).manhattanLength() < QtWidgets.QApplication.startDragDistance():
            return
        self._start_drag()

    def _start_drag(self):
        path = self.asset_path or ""
        drag = QtGui.QDrag(self)
        mime = QtCore.QMimeData()
        mime.setText(path)
        if path:
            mime.setUrls([QtCore.QUrl.fromLocalFile(path)])
        drag.setMimeData(mime)
        px = self.icon().pixmap(64, 64)
        drag.setPixmap(px)
        drag.setHotSpot(QtCore.QPoint(32, 32))
        drag.exec(QtCore.Qt.CopyAction | QtCore.Qt.MoveAction)


# ───────────────────────── Asset Image Icon ──────────────────────────

class AssetImageIcon(QtWidgets.QWidget):
    """Grid card: thumbnail + label."""

    def __init__(self, image_path, name, asset_data=None, icon_size=96,
                 asset_folder_path=None):
        super().__init__()
        self.image_size        = icon_size
        self.selected          = False
        self.name              = name
        self.asset_data        = asset_data or {}
        self.asset_path        = None
        self.asset_folder_path = asset_folder_path

        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.button = DraggableButton()
        self.button.setCheckable(True)
        self.button.setFixedSize(self.image_size, self.image_size)
        self.button.setIcon(QtGui.QIcon(QtGui.QPixmap(image_path)))
        self.button.setIconSize(QtCore.QSize(self.image_size - 8, self.image_size - 8))
        self.button.toggled.connect(self._on_toggle)
        self.button.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.button.customContextMenuRequested.connect(self._show_context_menu)

        display = name.split("_preview.jpg")[0]
        self.label = QtWidgets.QLabel(display)
        self.label.setFixedHeight(18)
        self.label.setAlignment(QtCore.Qt.AlignCenter)
        self.label.setToolTip(display)

        layout.addWidget(self.button, alignment=QtCore.Qt.AlignCenter)
        layout.addWidget(self.label)
        self.button.image_name = display

    def _on_toggle(self, checked):
        if checked:
            hl = self.palette().color(QtGui.QPalette.Highlight).name()
            self.button.setStyleSheet(f"QPushButton:checked {{ border: 2px solid {hl}; }}")
        else:
            self.button.setStyleSheet("")

    def update_size(self, size):
        self.image_size = size
        self.button.setFixedSize(size, size)
        self.button.setIconSize(QtCore.QSize(size - 8, size - 8))

    def _show_context_menu(self, pos):
        menu = QtWidgets.QMenu(self)
        act_ref     = menu.addAction("Import as USD Reference")
        act_sub     = menu.addAction("Import as Sublayer")
        act_ast     = menu.addAction("Import as Asset Reference")
        menu.addSeparator()
        act_path    = menu.addAction("Copy Path")
        act_explore = menu.addAction("Open in Explorer")
        act_info    = menu.addAction("Asset Info")
        action = menu.exec(self.button.mapToGlobal(pos))
        if action == act_ref:       self._do_import(METHOD_REFERENCE)
        elif action == act_sub:     self._do_import(METHOD_SUBLAYER)
        elif action == act_ast:     self._do_import(METHOD_ASTREFERENCE)
        elif action == act_path:    self._copy_path()
        elif action == act_explore: revealInExplorer(self._resolve_path())
        elif action == act_info:    self._show_info()

    def _resolve_path(self):
        if not self.asset_path:
            if self.asset_folder_path:
                self.asset_path = find_master_usd_in_folder(
                    self.asset_folder_path, self.name)
            if not self.asset_path:
                self.asset_path = findAssetWalk(self.name)
        return self.asset_path

    def _do_import(self, method):
        path = self._resolve_path()
        if path:
            try:
                import_asset(path, self.name, method)
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "Import Error", str(e))
        else:
            QtWidgets.QMessageBox.warning(self, "Not Found",
                                          f"Could not find USD for: {self.name}")

    def _copy_path(self):
        QtWidgets.QApplication.clipboard().setText(self._resolve_path() or "")

    def _show_info(self):
        lines = [f"<b>Name:</b> {self.name}"]
        for k, v in self.asset_data.items():
            lines.append(f"<b>{k}:</b> {v}")
        p = self._resolve_path()
        lines.append(f"<b>USD:</b> {p or 'Not found'}")
        if self.asset_folder_path:
            lines.append(f"<b>Folder:</b> {self.asset_folder_path}")
        QtWidgets.QMessageBox.information(self, "Asset Info", "<br>".join(lines))


# ─────────────────────── Asset List Row ──────────────────────────────

class AssetListRow(QtWidgets.QWidget):
    def __init__(self, name, asset_data=None, parent=None):
        super().__init__(parent)
        self.name       = name
        self.asset_data = asset_data or {}
        self.selected   = False
        self.asset_path = None

        self.setFixedHeight(36)
        self.setCursor(QtCore.Qt.PointingHandCursor)

        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(6, 2, 6, 2)
        layout.setSpacing(8)

        self.check = QtWidgets.QCheckBox()
        self.check.setFixedWidth(20)

        asset_type = self.asset_data.get("type", "Other")
        color = TYPE_COLORS.get(asset_type)
        type_badge = QtWidgets.QLabel(asset_type[:3].upper())
        type_badge.setFixedWidth(34)
        type_badge.setAlignment(QtCore.Qt.AlignCenter)
        if color:
            type_badge.setStyleSheet(
                f"background:{color}; color:#111; font-weight:bold; "
                "border-radius:3px; padding:1px 2px; font-size:8pt;")
        else:
            type_badge.setStyleSheet("font-weight:bold; font-size:8pt;")

        name_lbl = QtWidgets.QLabel(name)

        self.path_lbl = QtWidgets.QLabel("…")
        self.path_lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        pal = self.path_lbl.palette()
        pal.setColor(QtGui.QPalette.WindowText,
                     self.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.Text))
        self.path_lbl.setPalette(pal)

        open_btn = QtWidgets.QPushButton("📂")
        open_btn.setFlat(True)
        open_btn.setFixedSize(26, 26)
        open_btn.setToolTip("Open in Explorer")
        open_btn.clicked.connect(lambda: revealInExplorer(self._resolve_path()))

        layout.addWidget(self.check)
        layout.addWidget(type_badge)
        layout.addWidget(name_lbl, 1)
        layout.addWidget(self.path_lbl, 2)
        layout.addWidget(open_btn)

        self.check.stateChanged.connect(
            lambda s: setattr(self, 'selected', s == QtCore.Qt.Checked))

    def _resolve_path(self):
        if not self.asset_path:
            self.asset_path = findAssetWalk(self.name)
            short = self.asset_path or "Not found"
            self.path_lbl.setText(short[-60:] if len(short) > 60 else short)
        return self.asset_path

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self.check.setChecked(not self.check.isChecked())
        super().mousePressEvent(event)


# ──────────────────────── Subfolder Tree ─────────────────────────────

class SubfolderTreeWidget(QtWidgets.QTreeWidget):
    assetRequested = QtCore.Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.setDragEnabled(True)
        self.setDefaultDropAction(QtCore.Qt.CopyAction)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._context_menu)
        self._populate()

    def _populate(self):
        self.clear()
        root_item = QtWidgets.QTreeWidgetItem(self, [os.path.basename(PROJECT_PATH)])
        root_item.setData(0, QtCore.Qt.UserRole, PROJECT_PATH)
        self._walk(PROJECT_PATH, root_item)
        self.addTopLevelItem(root_item)
        root_item.setExpanded(True)

    def _walk(self, folder, parent_item):
        try:
            entries = sorted(os.scandir(folder),
                             key=lambda e: (not e.is_dir(), e.name.lower()))
        except PermissionError:
            return
        for entry in entries:
            child = QtWidgets.QTreeWidgetItem(parent_item, [entry.name])
            child.setData(0, QtCore.Qt.UserRole, entry.path)
            if entry.is_dir():
                child.setIcon(0, self.style().standardIcon(QtWidgets.QStyle.SP_DirIcon))
                self._walk(entry.path, child)
            else:
                if os.path.splitext(entry.name)[1].lower() in USD_EXTENSIONS:
                    child.setIcon(0, self.style().standardIcon(QtWidgets.QStyle.SP_FileIcon))
                else:
                    parent_item.removeChild(child)

    def _context_menu(self, pos):
        item = self.itemAt(pos)
        if not item:
            return
        path = item.data(0, QtCore.Qt.UserRole)
        menu = QtWidgets.QMenu(self)
        if path and os.path.isfile(path):
            act_ref = menu.addAction("Import as USD Reference")
            act_sub = menu.addAction("Import as Sublayer")
            act_ast = menu.addAction("Import as Asset Reference")
            menu.addSeparator()
            act_cp  = menu.addAction("Copy Path")
            act_exp = menu.addAction("Open in Explorer")
            action  = menu.exec(self.mapToGlobal(pos))
            if action == act_ref:   self.assetRequested.emit(path, METHOD_REFERENCE)
            elif action == act_sub: self.assetRequested.emit(path, METHOD_SUBLAYER)
            elif action == act_ast: self.assetRequested.emit(path, METHOD_ASTREFERENCE)
            elif action == act_cp:  QtWidgets.QApplication.clipboard().setText(path)
            elif action == act_exp: revealInExplorer(path)
        else:
            act_exp = menu.addAction("Open in Explorer")
            if menu.exec(self.mapToGlobal(pos)) == act_exp:
                revealInExplorer(path)

    def mimeData(self, items):
        mime = super().mimeData(items)
        paths = [i.data(0, QtCore.Qt.UserRole) for i in items
                 if i.data(0, QtCore.Qt.UserRole)]
        if paths:
            mime.setUrls([QtCore.QUrl.fromLocalFile(p) for p in paths])
            mime.setText("\n".join(paths))
        return mime

    def filter_item(self, item, text):
        child_vis = any(self.filter_item(item.child(c), text)
                        for c in range(item.childCount()))
        visible = (text in item.text(0).lower()) or child_vis
        item.setHidden(not visible)
        return visible


# ──────────────────────── Folder Grid Card ───────────────────────────

class FolderGridCard(QtWidgets.QFrame):
    """
    One collapsible card for a category folder (e.g. 'Characters').
    Header shows folder name + relative path + asset count.
    Body shows asset thumbnails in a responsive grid.
    """

    THUMB_SIZE    = 80
    HEADER_HEIGHT = 54

    def __init__(self, folder_name, folder_path, asset_entries,
                 asset_info_map, parent_picker, parent=None):
        super().__init__(parent)
        self.folder_name    = folder_name
        self.folder_path    = folder_path
        self.asset_entries  = asset_entries   # [{'name':str, 'path':str}, ...]
        self.asset_info_map = asset_info_map
        self.parent_picker  = parent_picker
        self.expanded       = True
        self._asset_widgets = []

        self.setFrameShape(QtWidgets.QFrame.StyledPanel)
        self.setFrameShadow(QtWidgets.QFrame.Raised)
        self.setStyleSheet(
            "FolderGridCard {"
            "  border: 1px solid palette(mid);"
            "  border-radius: 6px;"
            "  background: palette(base);"
            "}"
        )
        self._build_ui()

    # ── Build ─────────────────────────────────────────────────────────

    def _build_ui(self):
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        self._header = QtWidgets.QFrame()
        self._header.setFixedHeight(self.HEADER_HEIGHT)
        self._header.setCursor(QtCore.Qt.PointingHandCursor)
        self._header.mousePressEvent = lambda e: self.toggle_expand()
        self._header.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self._header.customContextMenuRequested.connect(self._header_context_menu)

        hl = QtWidgets.QHBoxLayout(self._header)
        hl.setContentsMargins(12, 0, 12, 0)
        hl.setSpacing(10)

        # Folder icon
        ico = QtWidgets.QLabel()
        ico.setFixedSize(32, 32)
        ico.setPixmap(
            self.style().standardIcon(QtWidgets.QStyle.SP_DirIcon).pixmap(32, 32))
        hl.addWidget(ico)

        # Name + path stacked
        name_col = QtWidgets.QVBoxLayout()
        name_col.setSpacing(1)
        name_lbl = QtWidgets.QLabel(self.folder_name)
        f = name_lbl.font(); f.setBold(True); f.setPointSize(f.pointSize() + 2)
        name_lbl.setFont(f)
        # Relative path hint
        try:
            rel = os.path.relpath(self.folder_path, PROJECT_PATH)
        except ValueError:
            rel = self.folder_path
        path_hint = QtWidgets.QLabel(rel)
        ph_pal = path_hint.palette()
        ph_pal.setColor(QtGui.QPalette.WindowText,
                        self.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.Text))
        path_hint.setPalette(ph_pal)
        ph_f = path_hint.font(); ph_f.setPointSize(ph_f.pointSize() - 1)
        path_hint.setFont(ph_f)
        name_col.addWidget(name_lbl)
        name_col.addWidget(path_hint)
        hl.addLayout(name_col, 1)

        # Count badge
        n = len(self.asset_entries)
        badge = QtWidgets.QLabel(f"{n} asset{'s' if n != 1 else ''}")
        badge.setStyleSheet(
            "color: palette(dark); background: palette(midlight);"
            "border-radius: 8px; padding: 2px 8px; font-size: 9pt;")
        hl.addWidget(badge)

        # Expand arrow
        self._arrow = QtWidgets.QLabel("▼")
        self._arrow.setFixedWidth(16)
        hl.addWidget(self._arrow)

        outer.addWidget(self._header)

        # Separator
        self._sep = QtWidgets.QFrame()
        self._sep.setFrameShape(QtWidgets.QFrame.HLine)
        self._sep.setFrameShadow(QtWidgets.QFrame.Sunken)
        outer.addWidget(self._sep)

        # Assets grid container
        self._assets_container = QtWidgets.QWidget()
        self._grid = QtWidgets.QGridLayout(self._assets_container)
        self._grid.setSpacing(8)
        self._grid.setContentsMargins(10, 10, 10, 10)
        self._grid.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        outer.addWidget(self._assets_container)

        self._populate_assets(cols=6)
        self._apply_expand_state()

    def _populate_assets(self, cols=6):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().setParent(None)
        self._asset_widgets.clear()

        for idx, entry in enumerate(self.asset_entries):
            asset_name        = entry['name']
            asset_folder_path = entry['path']
            asset_data        = self.asset_info_map.get(asset_name, {})
            img_path          = findImageByName(asset_name)

            w = AssetImageIcon(
                img_path, asset_name, asset_data,
                icon_size=self.THUMB_SIZE,
                asset_folder_path=asset_folder_path,
            )
            w.button.clicked.connect(self._make_select_cb(w))
            tip = (f"<b>{asset_name}</b>"
                   + "".join(f"<br>{k}: {v}" for k, v in asset_data.items())
                   + f"<br><i>{asset_folder_path}</i>")
            w.button.setToolTip(tip)
            self._grid.addWidget(w, idx // cols, idx % cols)
            self._asset_widgets.append(w)

    def reflow_columns(self, available_width):
        cols = max(1, (available_width - 24) // (self.THUMB_SIZE + 12))
        visible = [w for w in self._asset_widgets if w.isVisible()]
        for w in visible:
            self._grid.removeWidget(w)
        for idx, w in enumerate(visible):
            self._grid.addWidget(w, idx // cols, idx % cols)

    def _make_select_cb(self, widget):
        def cb():
            widget.selected = not widget.selected
            widget.button.setChecked(widget.selected)
            if widget.selected:
                if widget not in self.parent_picker.selected_assets:
                    self.parent_picker.selected_assets.append(widget)
            else:
                if widget in self.parent_picker.selected_assets:
                    self.parent_picker.selected_assets.remove(widget)
            self.parent_picker._update_sel_label()
        return cb

    # ── Expand / Collapse ─────────────────────────────────────────────

    def toggle_expand(self):
        self.expanded = not self.expanded
        self._apply_expand_state()

    def _apply_expand_state(self):
        self._assets_container.setVisible(self.expanded)
        self._sep.setVisible(self.expanded)
        self._arrow.setText("▼" if self.expanded else "▶")
        self.adjustSize()

    # ── Context menu ──────────────────────────────────────────────────

    def _header_context_menu(self, pos):
        menu = QtWidgets.QMenu(self)
        act_open = menu.addAction("Open Folder in Explorer")
        act_exp  = menu.addAction("Expand")
        act_col  = menu.addAction("Collapse")
        action = menu.exec(self._header.mapToGlobal(pos))
        if action == act_open:
            revealInExplorer(self.folder_path)
        elif action == act_exp:
            self.expanded = True
            self._apply_expand_state()
        elif action == act_col:
            self.expanded = False
            self._apply_expand_state()

    # ── Filtering ─────────────────────────────────────────────────────

    def apply_filter(self, text, type_filt):
        any_visible = False
        for w in self._asset_widgets:
            t = (w.asset_data or {}).get("type", "Other")
            vis = text in w.name.lower() and (type_filt == "All" or t == type_filt)
            w.setVisible(vis)
            if vis:
                any_visible = True
        self.setVisible(any_visible)
        return any_visible

    def deselect_all(self):
        for w in self._asset_widgets:
            w.selected = False
            w.button.setChecked(False)

    @property
    def asset_widgets(self):
        return self._asset_widgets


# ──────────────── Async folder scanner (QThread) ─────────────────────

class FolderScanWorker(QtCore.QThread):
    finished = QtCore.Signal(list)

    def run(self):
        result = scan_folder_structure(PROJECT_PATH)
        self.finished.emit(result)


# ─────────────────────────── Main Window ─────────────────────────────

class AssetPickerWindow(QtWidgets.QDialog):

    VIEW_GRID       = "grid"
    VIEW_LIST       = "list"
    VIEW_FOLDERGRID = "foldergrid"
    VIEW_FOLDERS    = "folders"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("2LOUD — Asset Import  [Houdini LOPs]")
        self.resize(1000, 720)
        self.setMinimumSize(640, 400)
        self.setAcceptDrops(True)

        self.selected_assets   = []
        self.all_asset_widgets = []
        self.list_widgets      = []
        self.folder_cards      = []
        self.current_view      = self.VIEW_GRID
        self.icon_size         = 96
        self._asset_info_map   = {}
        self._scan_worker      = None

        self._build_ui()
        self._load_asset_info()
        self._populate_grid()
        self._start_folder_scan()

    # ──────────────────── UI Construction ────────────────────

    def _build_ui(self):
        main = QtWidgets.QVBoxLayout(self)
        main.setContentsMargins(10, 10, 10, 10)
        main.setSpacing(6)

        # Header
        header = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("2LOUD  Asset Picker  —  LOPs")
        f = title.font(); f.setPointSize(f.pointSize() + 4); f.setBold(True)
        title.setFont(f)
        header.addWidget(title)
        header.addStretch()
        self.sel_label = QtWidgets.QLabel("0 selected")
        header.addWidget(self.sel_label)
        main.addLayout(header)

        # Import method
        method_bar = QtWidgets.QHBoxLayout()
        method_bar.setSpacing(4)
        method_bar.addWidget(QtWidgets.QLabel("Import as:"))
        self.method_combo = QtWidgets.QComboBox()
        self.method_combo.addItems([METHOD_REFERENCE, METHOD_SUBLAYER, METHOD_ASTREFERENCE])
        method_bar.addWidget(self.method_combo)
        self.method_hint = QtWidgets.QLabel()
        pal = self.method_hint.palette()
        pal.setColor(QtGui.QPalette.WindowText,
                     self.palette().color(QtGui.QPalette.Disabled, QtGui.QPalette.Text))
        self.method_hint.setPalette(pal)
        method_bar.addWidget(self.method_hint)
        method_bar.addStretch()
        self.method_combo.currentTextChanged.connect(self._update_method_hint)
        self._update_method_hint(self.method_combo.currentText())
        main.addLayout(method_bar)
        main.addWidget(self._hsep())

        # Toolbar
        toolbar = QtWidgets.QHBoxLayout()
        toolbar.setSpacing(4)
        self.search_box = QtWidgets.QLineEdit()
        self.search_box.setPlaceholderText("Search assets…")
        self.search_box.setFixedWidth(200)
        self.search_box.setClearButtonEnabled(True)
        self.search_box.textChanged.connect(self._apply_filters)
        toolbar.addWidget(self.search_box)

        self.type_combo = QtWidgets.QComboBox()
        for t in ASSET_TYPES:
            self.type_combo.addItem(t)
        self.type_combo.currentTextChanged.connect(self._apply_filters)
        toolbar.addWidget(self.type_combo)
        toolbar.addStretch()

        toolbar.addWidget(QtWidgets.QLabel("Size:"))
        self.size_slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.size_slider.setRange(60, 160)
        self.size_slider.setValue(96)
        self.size_slider.setFixedWidth(90)
        self.size_slider.setToolTip("Thumbnail size")
        self.size_slider.valueChanged.connect(self._on_size_changed)
        toolbar.addWidget(self.size_slider)

        self.btn_grid       = self._view_btn("Grid",    "Grid view",        lambda: self._set_view(self.VIEW_GRID))
        self.btn_list       = self._view_btn("List",    "List view",        lambda: self._set_view(self.VIEW_LIST))
        self.btn_foldergrid = self._view_btn("Folders", "Folder grid view", lambda: self._set_view(self.VIEW_FOLDERGRID))
        self.btn_tree       = self._view_btn("Tree",    "Folder tree view", lambda: self._set_view(self.VIEW_FOLDERS))
        self.btn_grid.setChecked(True)
        for b in (self.btn_grid, self.btn_list, self.btn_foldergrid, self.btn_tree):
            toolbar.addWidget(b)

        main.addLayout(toolbar)
        main.addWidget(self._hsep())

        # Stack
        self.stack = QtWidgets.QStackedWidget()
        main.addWidget(self.stack, 1)

        # Page 0 — Flat grid
        self.scroll = QtWidgets.QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.grid_content = QtWidgets.QWidget()
        self.grid_layout  = QtWidgets.QGridLayout(self.grid_content)
        self.grid_layout.setSpacing(6)
        self.grid_layout.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self.scroll.setWidget(self.grid_content)
        self.stack.addWidget(self.scroll)

        # Page 1 — List
        self.list_scroll = QtWidgets.QScrollArea()
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.list_content = QtWidgets.QWidget()
        self.list_vbox = QtWidgets.QVBoxLayout(self.list_content)
        self.list_vbox.setSpacing(0)
        self.list_vbox.setContentsMargins(0, 0, 0, 0)
        self.list_vbox.addStretch()
        self.list_scroll.setWidget(self.list_content)
        self.stack.addWidget(self.list_scroll)

        # Page 2 — Folder grid
        self.fg_scroll = QtWidgets.QScrollArea()
        self.fg_scroll.setWidgetResizable(True)
        self.fg_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.fg_content = QtWidgets.QWidget()
        self.fg_layout  = QtWidgets.QVBoxLayout(self.fg_content)
        self.fg_layout.setSpacing(12)
        self.fg_layout.setContentsMargins(8, 8, 8, 8)
        self._fg_placeholder = QtWidgets.QLabel("🔍  Scanning asset folders…")
        self._fg_placeholder.setAlignment(QtCore.Qt.AlignCenter)
        f2 = self._fg_placeholder.font(); f2.setPointSize(f2.pointSize() + 1)
        self._fg_placeholder.setFont(f2)
        self.fg_layout.addWidget(self._fg_placeholder)
        self.fg_layout.addStretch()
        self.fg_scroll.setWidget(self.fg_content)
        self.stack.addWidget(self.fg_scroll)

        # Page 3 — Tree
        self.tree = SubfolderTreeWidget()
        self.tree.assetRequested.connect(self._import_path_directly)
        self.stack.addWidget(self.tree)

        # Bottom bar
        main.addWidget(self._hsep())
        bottom = QtWidgets.QHBoxLayout()
        deselect_btn = QtWidgets.QPushButton("Deselect All")
        deselect_btn.clicked.connect(self._deselect_all)
        self.accept_btn = QtWidgets.QPushButton()
        self.accept_btn.setDefault(True)
        self._update_accept_label()
        self.method_combo.currentTextChanged.connect(lambda _: self._update_accept_label())
        cancel_btn = QtWidgets.QPushButton("Cancel")
        self.accept_btn.clicked.connect(self._accept)
        cancel_btn.clicked.connect(self._reject)
        bottom.addWidget(deselect_btn)
        bottom.addStretch()
        bottom.addWidget(cancel_btn)
        bottom.addWidget(self.accept_btn)
        main.addLayout(bottom)

    # ─────────────────── Method helpers ──────────────────────

    def _update_method_hint(self, method):
        hints = {
            METHOD_REFERENCE:    "Reference LOP  ·  asset as USD prim under /asset/<n>",
            METHOD_SUBLAYER:     "Sublayer LOP  ·  USD file added to stage layer stack",
            METHOD_ASTREFERENCE: "Asset Reference LOP  ·  asset reference file added",
        }
        self.method_hint.setText(hints.get(method, ""))

    def _update_accept_label(self):
        self.accept_btn.setText(f"Import as {self.method_combo.currentText()}")

    def current_method(self):
        return self.method_combo.currentText()

    def _hsep(self):
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setFrameShadow(QtWidgets.QFrame.Sunken)
        return sep

    def _view_btn(self, label, tip, slot):
        b = QtWidgets.QPushButton(label)
        b.setCheckable(True)
        b.setAutoExclusive(True)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        b.setFixedWidth(64)
        return b

    # ──────────────────── Data loading ───────────────────────

    def _load_asset_info(self):
        try:
            self._asset_info_map = getAssets()
        except Exception:
            self._asset_info_map = {}

    # ──────────────────── Flat Grid + List ───────────────────

    def _populate_grid(self):
        columns = max(1, (self.width() - 40) // (self.icon_size + 12))
        i = 0
        for asset_name, asset_data in self._asset_info_map.items():
            img_path = findImageByName(asset_name)
            w = AssetImageIcon(img_path, asset_name, asset_data, self.icon_size)
            w.button.clicked.connect(self._make_grid_callback(w))
            tip = (f"<b>{asset_name}</b>"
                   + "".join(f"<br>{k}: {v}" for k, v in asset_data.items()))
            w.button.setToolTip(tip)
            self.grid_layout.addWidget(w, i // columns, i % columns)
            self.all_asset_widgets.append(w)

            row = AssetListRow(asset_name, asset_data)
            self.list_vbox.insertWidget(self.list_vbox.count() - 1, row)
            self.list_widgets.append(row)
            i += 1

    # ──────────────────── Folder Grid (async scan) ───────────

    def _start_folder_scan(self):
        self._scan_worker = FolderScanWorker()
        self._scan_worker.finished.connect(self._on_scan_finished)
        self._scan_worker.start()

    def _on_scan_finished(self, structure):
        # Remove the scanning placeholder
        if self._fg_placeholder:
            self._fg_placeholder.setParent(None)
            self._fg_placeholder = None

        if not structure:
            lbl = QtWidgets.QLabel(f"No asset folders detected under:\n{PROJECT_PATH}")
            lbl.setAlignment(QtCore.Qt.AlignCenter)
            self.fg_layout.insertWidget(0, lbl)
            return

        available_w = max(300, self.fg_scroll.viewport().width() - 20)

        for entry in structure:
            card = FolderGridCard(
                folder_name    = entry['name'],
                folder_path    = entry['path'],
                asset_entries  = entry['assets'],
                asset_info_map = self._asset_info_map,
                parent_picker  = self,
            )
            card.reflow_columns(available_w)
            self.fg_layout.insertWidget(self.fg_layout.count() - 1, card)
            self.folder_cards.append(card)

        self._apply_filters()

    # ─────────────────── Filtering ───────────────────────────

    def _apply_filters(self):
        text      = self.search_box.text().lower()
        type_filt = self.type_combo.currentText()

        for w in self.all_asset_widgets:
            t = (w.asset_data or {}).get("type", "Other")
            w.setVisible(text in w.name.lower() and (type_filt == "All" or t == type_filt))

        for row in self.list_widgets:
            t = (row.asset_data or {}).get("type", "Other")
            row.setVisible(text in row.name.lower() and (type_filt == "All" or t == type_filt))

        for card in self.folder_cards:
            card.apply_filter(text, type_filt)

        for i in range(self.tree.topLevelItemCount()):
            self.tree.filter_item(self.tree.topLevelItem(i), text)

    # ────────────────── View Switching ───────────────────────

    def _set_view(self, mode):
        self.current_view = mode
        self.btn_grid.setChecked(mode       == self.VIEW_GRID)
        self.btn_list.setChecked(mode       == self.VIEW_LIST)
        self.btn_foldergrid.setChecked(mode == self.VIEW_FOLDERGRID)
        self.btn_tree.setChecked(mode       == self.VIEW_FOLDERS)
        self.size_slider.setEnabled(mode    == self.VIEW_GRID)
        self.stack.setCurrentIndex({
            self.VIEW_GRID:       0,
            self.VIEW_LIST:       1,
            self.VIEW_FOLDERGRID: 2,
            self.VIEW_FOLDERS:    3,
        }[mode])

    # ────────────────── Icon Size ─────────────────────────────

    def _on_size_changed(self, value):
        self.icon_size = value
        for w in self.all_asset_widgets:
            w.update_size(value)
        columns = max(1, self.scroll.viewport().width() // (value + 12))
        visible = [w for w in self.all_asset_widgets if w.isVisible()]
        for idx, w in enumerate(visible):
            self.grid_layout.removeWidget(w)
            self.grid_layout.addWidget(w, idx // columns, idx % columns)

    # ────────────────── Selection ─────────────────────────────

    def _make_grid_callback(self, widget):
        def cb():
            widget.selected = not widget.selected
            widget.button.setChecked(widget.selected)
            if widget.selected:
                if widget not in self.selected_assets:
                    self.selected_assets.append(widget)
            else:
                if widget in self.selected_assets:
                    self.selected_assets.remove(widget)
            self._update_sel_label()
        return cb

    def _update_sel_label(self):
        n = (len(self.selected_assets)
             + sum(1 for r in self.list_widgets if r.selected))
        self.sel_label.setText(f"{n} selected")

    def _deselect_all(self):
        for w in self.all_asset_widgets:
            w.selected = False
            w.button.setChecked(False)
        for row in self.list_widgets:
            row.check.setChecked(False)
        for card in self.folder_cards:
            card.deselect_all()
        self.selected_assets.clear()
        self._update_sel_label()

    # ────────────────── Import ────────────────────────────────

    def _accept(self):
        to_import = list(self.selected_assets)
        names = {a.name for a in to_import}

        for row in self.list_widgets:
            if row.selected and row.name not in names:
                to_import.append(row)
                names.add(row.name)

        for card in self.folder_cards:
            for w in card.asset_widgets:
                if w.selected and w.name not in names:
                    to_import.append(w)
                    names.add(w.name)

        if not to_import:
            QtWidgets.QMessageBox.information(
                self, "Nothing selected", "Please select at least one asset.")
            return

        method = self.current_method()
        errors = []
        try:
            lop_net = _get_lop_network()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "LOP Network Error", str(e))
            return

        for asset in to_import:
            try:
                pth = (asset._resolve_path()
                       if hasattr(asset, '_resolve_path')
                       else findAssetWalk(asset.name))
                if pth:
                    import_asset(pth, asset.name, method, lop_net)
                else:
                    errors.append(f"Not found: {asset.name}")
            except Exception as e:
                errors.append(f"{asset.name}: {e}")

        if errors:
            QtWidgets.QMessageBox.warning(self, "Import Errors", "\n".join(errors))

        self.selected_assets.clear()
        self._update_sel_label()

    def _reject(self):
        super().reject()

    def _import_path_directly(self, path, method):
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            lop_net = _get_lop_network()
            import_asset(path, name, method, lop_net)
        except Exception as e:
            QtWidgets.QMessageBox.warning(self, "Import Error", str(e))

    # ────────────────── Drop ──────────────────────────────────

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        method = self.current_method()
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if os.path.splitext(path)[1].lower() in USD_EXTENSIONS:
                name = os.path.splitext(os.path.basename(path))[0]
                try:
                    lop_net = _get_lop_network()
                    import_asset(path, name, method, lop_net)
                except Exception as e:
                    QtWidgets.QMessageBox.warning(self, "Import Error", str(e))
            else:
                QtWidgets.QMessageBox.warning(
                    self, "Unsupported File",
                    f"Cannot import: {os.path.basename(path)}\n"
                    "Supported: .usda  .usdc  .usd  .usdz")

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'all_asset_widgets') and self.current_view == self.VIEW_GRID:
            self._on_size_changed(self.icon_size)
        if hasattr(self, 'folder_cards') and self.current_view == self.VIEW_FOLDERGRID:
            w = self.fg_scroll.viewport().width() - 20
            for card in self.folder_cards:
                card.reflow_columns(w)

    def closeEvent(self, event):
        if self._scan_worker and self._scan_worker.isRunning():
            self._scan_worker.quit()
            self._scan_worker.wait(2000)
        super().closeEvent(event)


# ─────────────────────────── Entry Point ─────────────────────────────

def show():
    parent = None
    if hou is not None:
        try:
            parent = hou.qt.mainWindow()
        except Exception:
            pass
    win = AssetPickerWindow(parent)
    win.show()
    return win


_win = show()