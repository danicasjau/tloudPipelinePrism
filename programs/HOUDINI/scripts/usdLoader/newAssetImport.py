# ///////////////////////////////////////////////////////////////////////////////////////
# newAssetImport - Modern Houdini asset import UI with grid-based card layout
# by 2LOUD - Advanced asset selection dialog with previews and variant handling
# ///////////////////////////////////////////////////////////////////////////////////////
import sys
import os
import json
import subprocess

try:
    from PySide6 import QtWidgets, QtCore, QtGui
    from PySide6.QtWidgets import QApplication
except ImportError:
    from PySide2 import QtWidgets, QtCore, QtGui
    from PySide2.QtWidgets import QApplication

try:
    import hou
except ImportError:
    hou = None
    print("Warning: hou module not found — running outside Houdini")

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
    "Other":       "#aaaaaa",
}

METHOD_REFERENCE    = "USD Reference"
METHOD_SUBLAYER     = "Sublayer"
METHOD_ASTREFERENCE = "Asset Reference"

USD_EXTENSIONS = {".usda", ".usdc", ".usd", ".usdz"}

# Layout constants
_GRID_SPACING = 8    # px gap between cards
_CARD_PAD     = 5    # inner padding around thumbnail
_CARD_LABEL   = 24   # height of name label below thumbnail
_CARD_RADIUS  = 7    # card corner radius


# ──────────────────────────────── Data ───────────────────────────────

def getAssets():
    with open(ASSET_INFO_JSON, "r", encoding="utf-8") as f:
        return json.load(f)["assets"]

def findImageByName(name):
    p = os.path.join(ASSET_INFO_PATH, f"{name}_preview.jpg")
    return p if os.path.exists(p) else os.path.join(ASSET_INFO_PATH, r"fallbacks\noFileBig.jpg")

def findAssetWalk(assetName):
    target = f"{assetName}_asset_master.usda"
    for root, _, files in os.walk(PROJECT_PATH):
        if target in files:
            return os.path.join(root, target)
    return None

def revealInExplorer(path):
    if not path:
        return
    if os.path.exists(path):
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        folder = os.path.dirname(path)
        if os.path.exists(folder):
            subprocess.Popen(f'explorer "{folder}"')


# ──────────────────────────── Houdini LOPs ───────────────────────────

def _get_lop_network():
    if hou is None:
        raise RuntimeError("Houdini is not available.")
    for pane in hou.ui.paneTabs():
        if pane.type() == hou.paneTabType.NetworkEditor:
            pwd = pane.pwd()
            if pwd and pwd.childTypeCategory() == hou.lopNodeTypeCategory():
                return pwd
    stage = hou.node("/stage") or hou.node("/").createNode("lopnet", "stage")
    return stage

def _safe(name):
    return name.replace(" ", "_").replace("-", "_")

def _wire(node, net):
    tips = [n for n in net.children() if n != node and not n.outputs()]
    if tips:
        node.setInput(0, tips[-1])
    node.moveToGoodPosition()
    node.setDisplayFlag(True)

def import_asset(path, name, method=METHOD_ASTREFERENCE, net=None, startPath=None):
    if (startPath == None): startPath = "asset"
    if hou is None:
        raise RuntimeError("hou not available")
    net = net or _get_lop_network()
    sn  = _safe(name)

    startPath = f"env_{sn}"

    if method == METHOD_SUBLAYER:
        n = net.createNode("sublayer", f"sub_{sn}")
        n.parm("files").set(1)
        n.parm("filepath").set(path)
    elif method == METHOD_REFERENCE:
        n = net.createNode("reference", f"ref_{sn}")
        n.parm("filepath").set(path)
        n.parm("primpath").set(f"/{startPath}/{sn}")
    else:  # Asset Reference (default)
        n = net.createNode("assetreference", f"ref_{sn}")
        n.parm("filepath").set(path)
        n.parm("primpath").set(f"/{startPath}/{sn}")
    _wire(n, net)
    return n


# ──────────────────────────── Asset Card ─────────────────────────────

class AssetCard(QtWidgets.QWidget):
    """
    Fully custom-painted thumbnail card.

    • Left-click  → toggle selection
    • Drag        → drag USD file path
    • Right-click → context menu (import / copy / explore / info)

    The card renders its own background, thumbnail (center-cropped),
    type badge, selection checkmark and name label — no child widgets.
    """

    selectionChanged = QtCore.Signal(bool)

    # Palette (dark, Houdini-native)
    _C_BG_NORM  = QtGui.QColor(40,  40,  46)
    _C_BG_HOVER = QtGui.QColor(56,  56,  64)
    _C_BG_SEL   = QtGui.QColor(28,  55, 125)
    _C_BDR_NORM = QtGui.QColor(55,  55,  62)
    _C_BDR_HOV  = QtGui.QColor(95,  95, 108)
    _C_BDR_SEL  = QtGui.QColor(80, 140, 255)
    _C_TINT_SEL = QtGui.QColor(55, 115, 245,  55)
    _C_TINT_HOV = QtGui.QColor(255, 255, 255, 12)
    _C_NAME     = QtGui.QColor(210, 210, 218)
    _C_NAME_SEL = QtGui.QColor(185, 205, 255)
    _C_CHECK_BG = QtGui.QColor(80,  140, 255)

    def __init__(self, image_path, name, asset_data=None, thumb=96, parent=None):
        super().__init__(parent)
        self.name       = name
        self.asset_data = asset_data or {}
        self.selected   = False
        self.asset_path = None
        self._thumb     = thumb
        self._img_path  = image_path
        self._hovered   = False
        self._drag_pos  = None
        self._px_cache  = {}

        self.setAttribute(QtCore.Qt.WA_Hover)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ctx_menu)
        self._fix_size()

    # ── Size ──────────────────────────────────────────────────────────

    def _fix_size(self):
        w = self._thumb + _CARD_PAD * 2
        h = w + _CARD_LABEL
        self.setFixedSize(w, h)

    def update_thumb(self, size):
        self._thumb = size
        self._px_cache.clear()
        self._fix_size()
        self.update()

    # ── Pixmap helper (scale-to-fill + center-crop) ───────────────────

    def _px(self, size):
        if size not in self._px_cache:
            pm = QtGui.QPixmap(self._img_path)
            if pm.isNull():
                pm = QtGui.QPixmap(size, size)
                pm.fill(QtGui.QColor(50, 50, 56))
            pm = pm.scaled(size, size,
                           QtCore.Qt.KeepAspectRatioByExpanding,
                           QtCore.Qt.SmoothTransformation)
            if pm.width() > size or pm.height() > size:
                x = (pm.width()  - size) // 2
                y = (pm.height() - size) // 2
                pm = pm.copy(x, y, size, size)
            self._px_cache[size] = pm
        return self._px_cache[size]

    # ── Paint ─────────────────────────────────────────────────────────

    def paintEvent(self, _):
        s, pad = self._thumb, _CARD_PAD
        p = QtGui.QPainter(self)
        p.setRenderHints(
            QtGui.QPainter.Antialiasing |
            QtGui.QPainter.SmoothPixmapTransform)
        W, H = self.width(), self.height()
        R = _CARD_RADIUS

        # ── Card background ──────────────────────────────────────────
        if self.selected:
            bg = self._C_BG_SEL
        elif self._hovered:
            bg = self._C_BG_HOVER
        else:
            bg = self._C_BG_NORM
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(0, 0, W, H, R, R)

        # ── Thumbnail (clipped to rounded rect) ───────────────────────
        tr   = QtCore.QRect(pad, pad, s, s)
        clip = QtGui.QPainterPath()
        clip.addRoundedRect(QtCore.QRectF(tr), 4, 4)
        p.save()
        p.setClipPath(clip)
        p.drawPixmap(tr, self._px(s))
        if self.selected:
            p.fillRect(tr, self._C_TINT_SEL)
        elif self._hovered:
            p.fillRect(tr, self._C_TINT_HOV)
        p.restore()

        # ── Card border ───────────────────────────────────────────────
        if self.selected:
            bc, bw = self._C_BDR_SEL, 2.0
        elif self._hovered:
            bc, bw = self._C_BDR_HOV, 1.0
        else:
            bc, bw = self._C_BDR_NORM, 1.0
        p.setPen(QtGui.QPen(bc, bw))
        p.setBrush(QtCore.Qt.NoBrush)
        h2 = bw / 2.0
        p.drawRoundedRect(QtCore.QRectF(h2, h2, W - bw, H - bw), R, R)

        # ── Type badge (bottom-left of thumbnail) ─────────────────────
        atype  = self.asset_data.get("type", "Other")
        bcol   = QtGui.QColor(TYPE_COLORS.get(atype, "#aaaaaa"))
        btext  = atype[:3].upper()
        bw2, bh = 30, 15
        br = QtCore.QRect(pad + 4, pad + s - bh - 4, bw2, bh)
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(bcol)
        p.drawRoundedRect(br, 3, 3)
        p.setPen(QtGui.QColor("#111"))
        bf = QtGui.QFont(p.font())
        bf.setPointSize(6)
        bf.setBold(True)
        p.setFont(bf)
        p.drawText(br, QtCore.Qt.AlignCenter, btext)

        # ── Selection checkmark (top-right of thumbnail) ──────────────
        if self.selected:
            ck = 18
            ck_r = QtCore.QRect(pad + s - ck - 3, pad + 3, ck, ck)
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(self._C_CHECK_BG)
            p.drawEllipse(ck_r)
            cx = float(ck_r.x() + ck_r.width()  / 2)
            cy = float(ck_r.y() + ck_r.height() / 2)
            ck_path = QtGui.QPainterPath()
            ck_path.moveTo(cx - 4.5, cy + 0.5)
            ck_path.lineTo(cx - 1.0, cy + 4.5)
            ck_path.lineTo(cx + 5.0, cy - 4.0)
            p.setPen(QtGui.QPen(QtGui.QColor("white"), 2.2,
                               QtCore.Qt.SolidLine,
                               QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin))
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawPath(ck_path)

        # ── Name label ────────────────────────────────────────────────
        lrect = QtCore.QRect(pad, pad + s + 2, s, _CARD_LABEL - 2)
        p.setPen(self._C_NAME_SEL if self.selected else self._C_NAME)
        nf = QtGui.QFont(p.font())
        nf.setPointSize(8)
        nf.setBold(False)
        p.setFont(nf)
        fm = QtGui.QFontMetrics(nf)
        p.drawText(lrect,
                   QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop,
                   fm.elidedText(self.name, QtCore.Qt.ElideRight, s - 2))
        p.end()

    # ── Mouse events ──────────────────────────────────────────────────

    def enterEvent(self, _):
        self._hovered = True
        self.update()

    def leaveEvent(self, _):
        self._hovered = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self._drag_pos = e.pos()
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton and self._drag_pos is not None:
            if (e.pos() - self._drag_pos).manhattanLength() < \
               QtWidgets.QApplication.startDragDistance():
                self._toggle()
            self._drag_pos = None
        super().mouseReleaseEvent(e)

    def mouseMoveEvent(self, e):
        if (e.buttons() & QtCore.Qt.LeftButton) and self._drag_pos is not None:
            if (e.pos() - self._drag_pos).manhattanLength() >= \
               QtWidgets.QApplication.startDragDistance():
                self._drag_pos = None
                self._do_drag()
        super().mouseMoveEvent(e)

    # ── Selection ─────────────────────────────────────────────────────

    def _toggle(self):
        self.selected = not self.selected
        self.selectionChanged.emit(self.selected)
        self.update()

    def set_selected(self, val):
        if self.selected != val:
            self.selected = val
            self.selectionChanged.emit(val)
            self.update()

    # ── Drag ──────────────────────────────────────────────────────────

    def _do_drag(self):
        path = self.resolve_path() or ""
        drag = QtGui.QDrag(self)
        mime = QtCore.QMimeData()
        mime.setText(path)
        if path:
            mime.setUrls([QtCore.QUrl.fromLocalFile(path)])
        drag.setMimeData(mime)
        drag.setPixmap(self._px(48))
        drag.setHotSpot(QtCore.QPoint(24, 24))
        drag.exec(QtCore.Qt.CopyAction)

    # ── Context menu ──────────────────────────────────────────────────

    def _ctx_menu(self, pos):
        menu = QtWidgets.QMenu(self)
        a_ast  = menu.addAction("Import as Asset Reference")
        a_ref  = menu.addAction("Import as USD Reference")
        a_sub  = menu.addAction("Import as Sublayer")
        menu.addSeparator()
        a_cp   = menu.addAction("Copy USD Path")
        a_exp  = menu.addAction("Open in Explorer")
        a_info = menu.addAction("Asset Info…")
        act = menu.exec(self.mapToGlobal(pos))
        if   act == a_ast:  self._do_import(METHOD_ASTREFERENCE)
        elif act == a_ref:  self._do_import(METHOD_REFERENCE)
        elif act == a_sub:  self._do_import(METHOD_SUBLAYER)
        elif act == a_cp:   QtWidgets.QApplication.clipboard().setText(self.resolve_path() or "")
        elif act == a_exp:  revealInExplorer(self.resolve_path())
        elif act == a_info: self._show_info()

    # ── Path / Import ─────────────────────────────────────────────────

    def resolve_path(self):
        if not self.asset_path:
            self.asset_path = findAssetWalk(self.name)
        return self.asset_path

    def _do_import(self, method):
        p = self.resolve_path()
        if p:
            try:
                import_asset(p, self.name, method)
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "Import Error", str(e))
        else:
            QtWidgets.QMessageBox.warning(
                self, "Not Found", f"No USD file found for:\n{self.name}")

    def _show_info(self):
        lines = [f"<b>Name:</b> {self.name}"]
        for k, v in self.asset_data.items():
            lines.append(f"<b>{k}:</b> {v}")
        lines.append(f"<b>USD:</b> {self.resolve_path() or '— not found —'}")
        QtWidgets.QMessageBox.information(self, "Asset Info", "<br>".join(lines))


# ──────────────────────────── List Row ───────────────────────────────

class AssetListRow(QtWidgets.QFrame):
    """
    A single row in the list view.
    Click anywhere on the row to toggle selection.
    Right-click for context menu.
    """

    selectionChanged = QtCore.Signal(bool)

    def __init__(self, name, asset_data=None, parent=None):
        super().__init__(parent)
        self.name       = name
        self.asset_data = asset_data or {}
        self.selected   = False
        self.asset_path = None

        self.setFixedHeight(38)
        self.setCursor(QtCore.Qt.PointingHandCursor)
        self.setFrameShape(QtWidgets.QFrame.NoFrame)
        self.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._ctx_menu)

        ly = QtWidgets.QHBoxLayout(self)
        ly.setContentsMargins(10, 0, 10, 0)
        ly.setSpacing(8)

        # Selection dot
        self._dot = QtWidgets.QLabel()
        self._dot.setFixedSize(12, 12)
        ly.addWidget(self._dot)

        # Type badge
        atype = self.asset_data.get("type", "Other")
        col   = TYPE_COLORS.get(atype, "#aaaaaa")
        badge = QtWidgets.QLabel(atype[:3].upper())
        badge.setFixedSize(34, 18)
        badge.setAlignment(QtCore.Qt.AlignCenter)
        badge.setStyleSheet(
            f"background:{col}; color:#111; font-weight:bold; "
            "border-radius:3px; font-size:7pt;")
        ly.addWidget(badge)

        # Name
        nl = QtWidgets.QLabel(name)
        nl.setStyleSheet("font-size:9pt;")
        ly.addWidget(nl, 1)

        # Path preview
        self._path_lbl = QtWidgets.QLabel("…")
        self._path_lbl.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        self._path_lbl.setStyleSheet("color:#666; font-size:8pt;")
        ly.addWidget(self._path_lbl, 2)

        # Explorer button
        btn = QtWidgets.QPushButton("📂")
        btn.setFlat(True)
        btn.setFixedSize(26, 26)
        btn.setToolTip("Open in Explorer")
        btn.clicked.connect(lambda: revealInExplorer(self.resolve_path()))
        ly.addWidget(btn)

        self._refresh_style()

    def _refresh_style(self):
        if self.selected:
            self.setStyleSheet(
                "AssetListRow { background:#1a2c50; "
                "border-left:3px solid #5080ff; "
                "border-bottom:1px solid #243050; }")
            self._dot.setStyleSheet(
                "background:#5080ff; border-radius:6px;")
        else:
            self.setStyleSheet(
                "AssetListRow { background:transparent; "
                "border-left:3px solid transparent; "
                "border-bottom:1px solid #252525; }")
            self._dot.setStyleSheet(
                "background:#444; border-radius:6px;")

    def mousePressEvent(self, e):
        if e.button() == QtCore.Qt.LeftButton:
            self.selected = not self.selected
            self._refresh_style()
            self.selectionChanged.emit(self.selected)
        super().mousePressEvent(e)

    def set_selected(self, val):
        if self.selected != val:
            self.selected = val
            self._refresh_style()
            self.selectionChanged.emit(val)

    def resolve_path(self):
        if not self.asset_path:
            self.asset_path = findAssetWalk(self.name)
            s = self.asset_path or "Not found"
            self._path_lbl.setText(s[-55:] if len(s) > 55 else s)
        return self.asset_path

    def _ctx_menu(self, pos):
        menu = QtWidgets.QMenu(self)
        a_ast = menu.addAction("Import as Asset Reference")
        a_ref = menu.addAction("Import as USD Reference")
        a_sub = menu.addAction("Import as Sublayer")
        menu.addSeparator()
        a_cp  = menu.addAction("Copy Path")
        a_exp = menu.addAction("Open in Explorer")
        act = menu.exec(self.mapToGlobal(pos))
        if   act == a_ast: self._do_import(METHOD_ASTREFERENCE)
        elif act == a_ref: self._do_import(METHOD_REFERENCE)
        elif act == a_sub: self._do_import(METHOD_SUBLAYER)
        elif act == a_cp:  QtWidgets.QApplication.clipboard().setText(self.resolve_path() or "")
        elif act == a_exp: revealInExplorer(self.resolve_path())

    def _do_import(self, method):
        p = self.resolve_path()
        if p:
            try:
                import_asset(p, self.name, method)
            except Exception as e:
                QtWidgets.QMessageBox.warning(self, "Import Error", str(e))
        else:
            QtWidgets.QMessageBox.warning(
                self, "Not Found", f"No USD file found for:\n{self.name}")


# ──────────────────────────── Main Dialog ────────────────────────────

class AssetPickerWindow(QtWidgets.QDialog):

    VIEW_GRID = "grid"
    VIEW_LIST = "list"

    _HINTS = {
        METHOD_ASTREFERENCE: "Asset Reference LOP — adds asset reference to stage",
        METHOD_REFERENCE:    "Reference LOP — USD prim reference under /asset/<name>",
        METHOD_SUBLAYER:     "Sublayer LOP — adds USD layer to stage layer stack",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("2LOUD — Asset Import  [Houdini LOPs]")
        self.resize(1060, 720)
        self.setMinimumSize(600, 420)
        self.setAcceptDrops(True)

        self.all_cards    = []
        self.list_rows    = []
        self.current_view = self.VIEW_GRID
        self.icon_size    = 96
        self._info        = {}

        self._build_ui()
        self._load()
        # Correct reflow once the window is actually shown and geometry is valid
        QtCore.QTimer.singleShot(0, self._reflow_grid)

    # ─────────────────────── UI construction ─────────────────────────

    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 10, 12, 10)
        root.setSpacing(8)

        # ── Title row ─────────────────────────────────────────────────
        trow = QtWidgets.QHBoxLayout()
        title = QtWidgets.QLabel("2LOUD  Asset Picker  —  LOPs")
        f = title.font(); f.setPointSize(f.pointSize() + 4); f.setBold(True)
        title.setFont(f)
        trow.addWidget(title)
        trow.addStretch()
        self._sel_lbl = QtWidgets.QLabel("0 selected")
        self._sel_lbl.setStyleSheet("color:#888; font-size:9pt;")
        trow.addWidget(self._sel_lbl)
        root.addLayout(trow)

        # ── Import method ─────────────────────────────────────────────
        mrow = QtWidgets.QHBoxLayout()
        mrow.setSpacing(6)
        mrow.addWidget(QtWidgets.QLabel("Import as:"))
        self.method_combo = QtWidgets.QComboBox()
        self.method_combo.addItems([METHOD_ASTREFERENCE, METHOD_REFERENCE, METHOD_SUBLAYER])
        self.method_combo.setFixedWidth(165)
        mrow.addWidget(self.method_combo)
        self._hint_lbl = QtWidgets.QLabel()
        self._hint_lbl.setStyleSheet("color:#666; font-size:8pt;")
        mrow.addWidget(self._hint_lbl)
        mrow.addStretch()
        self.method_combo.currentTextChanged.connect(self._on_method_changed)
        self._on_method_changed(METHOD_ASTREFERENCE)
        root.addLayout(mrow)
        root.addWidget(self._sep())

        # ── Toolbar ───────────────────────────────────────────────────
        tb = QtWidgets.QHBoxLayout()
        tb.setSpacing(6)

        self._search = QtWidgets.QLineEdit()
        self._search.setPlaceholderText("Search assets…")
        self._search.setFixedWidth(220)
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._apply_filter)
        tb.addWidget(self._search)

        self._type_cb = QtWidgets.QComboBox()
        self._type_cb.addItems(ASSET_TYPES)
        self._type_cb.currentTextChanged.connect(self._apply_filter)
        tb.addWidget(self._type_cb)
        tb.addStretch()

        self._size_lbl = QtWidgets.QLabel("Size:")
        self._size_sl  = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self._size_sl.setRange(60, 180)
        self._size_sl.setValue(96)
        self._size_sl.setFixedWidth(100)
        self._size_sl.setToolTip("Thumbnail size")
        self._size_sl.valueChanged.connect(self._on_size_changed)
        tb.addWidget(self._size_lbl)
        tb.addWidget(self._size_sl)

        self._btn_grid = self._view_btn("⊞  Grid", "Grid view",
                                        lambda: self._set_view(self.VIEW_GRID))
        self._btn_list = self._view_btn("≡  List", "List view",
                                        lambda: self._set_view(self.VIEW_LIST))
        self._btn_grid.setChecked(True)
        tb.addWidget(self._btn_grid)
        tb.addWidget(self._btn_list)
        root.addLayout(tb)
        root.addWidget(self._sep())

        # ── Stacked pages ─────────────────────────────────────────────
        self.stack = QtWidgets.QStackedWidget()
        root.addWidget(self.stack, 1)

        # Page 0: Grid
        self._grid_scroll = QtWidgets.QScrollArea()
        self._grid_scroll.setWidgetResizable(True)
        self._grid_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self._grid_scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self._grid_body = QtWidgets.QWidget()
        self._grid_body.setContentsMargins(0, 0, 0, 0)
        self._grid_layout = QtWidgets.QGridLayout(self._grid_body)
        self._grid_layout.setSpacing(_GRID_SPACING)
        self._grid_layout.setContentsMargins(8, 8, 8, 8)
        self._grid_layout.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
        self._grid_scroll.setWidget(self._grid_body)
        self.stack.addWidget(self._grid_scroll)

        # Page 1: List
        self._list_scroll = QtWidgets.QScrollArea()
        self._list_scroll.setWidgetResizable(True)
        self._list_scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        self._list_body = QtWidgets.QWidget()
        self._list_layout = QtWidgets.QVBoxLayout(self._list_body)
        self._list_layout.setSpacing(1)
        self._list_layout.setContentsMargins(4, 4, 4, 4)
        self._list_layout.addStretch()
        self._list_scroll.setWidget(self._list_body)
        self.stack.addWidget(self._list_scroll)

        # ── Bottom bar ────────────────────────────────────────────────
        root.addWidget(self._sep())
        bot = QtWidgets.QHBoxLayout()
        bot.setSpacing(6)

        sa_btn = QtWidgets.QPushButton("Select All")
        sa_btn.setFixedWidth(88)
        sa_btn.clicked.connect(self._select_all_visible)
        ds_btn = QtWidgets.QPushButton("Deselect All")
        ds_btn.setFixedWidth(88)
        ds_btn.clicked.connect(self._deselect_all)

        self._import_btn = QtWidgets.QPushButton()
        self._import_btn.setDefault(True)
        self._import_btn.setMinimumWidth(210)
        self._import_btn.setStyleSheet(
            "QPushButton { background:#2456b0; color:#e8eeff; border-radius:4px; "
            "              padding:5px 18px; font-weight:bold; font-size:9pt; }"
            "QPushButton:hover   { background:#3568c8; }"
            "QPushButton:pressed { background:#1a44a0; }")

        cancel_btn = QtWidgets.QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        self._import_btn.clicked.connect(self._do_import)
        self.method_combo.currentTextChanged.connect(lambda _: self._update_import_btn())

        bot.addWidget(sa_btn)
        bot.addWidget(ds_btn)
        bot.addStretch()
        bot.addWidget(cancel_btn)
        bot.addWidget(self._import_btn)
        root.addLayout(bot)

        self._update_import_btn()

    def _sep(self):
        s = QtWidgets.QFrame()
        s.setFrameShape(QtWidgets.QFrame.HLine)
        s.setFrameShadow(QtWidgets.QFrame.Sunken)
        return s

    def _view_btn(self, label, tip, slot):
        b = QtWidgets.QPushButton(label)
        b.setCheckable(True)
        b.setAutoExclusive(True)
        b.setToolTip(tip)
        b.clicked.connect(slot)
        b.setFixedWidth(76)
        return b

    # ─────────────────────── Hints & Labels ──────────────────────────

    def _on_method_changed(self, m):
        self._hint_lbl.setText(self._HINTS.get(m, ""))
        self._update_import_btn()

    def _update_import_btn(self):
        n = self._sel_count()
        m = self.method_combo.currentText()
        txt = (f"Import {n} asset{'s' if n != 1 else ''}  →  {m}"
               if n else f"Import  →  {m}")
        try:
            self._import_btn.setText(txt)
        except:
            pass

    def _update_sel_lbl(self):
        n = self._sel_count()
        self._sel_lbl.setText(f"{n} selected" if n else "0 selected")
        self._update_import_btn()

    def _sel_count(self):
        return (sum(1 for c in self.all_cards  if c.selected) +
                sum(1 for r in self.list_rows  if r.selected))

    # ─────────────────────── Load & Populate ─────────────────────────

    def _load(self):
        try:
            self._info = getAssets()
        except Exception:
            self._info = {}

        # Estimate initial column count from window size
        card_w = self.icon_size + _CARD_PAD * 2
        est_vw = max(800, self.width() - 40)
        cols   = max(1, (est_vw - 16) // (card_w + _GRID_SPACING))

        for idx, (name, data) in enumerate(self._info.items()):
            img = findImageByName(name)

            # Grid card
            c = AssetCard(img, name, data, self.icon_size)
            c.selectionChanged.connect(lambda _: self._update_sel_lbl())
            c.setToolTip(
                f"<b>{name}</b>" +
                "".join(f"<br>{k}: {v}" for k, v in data.items()))
            self._grid_layout.addWidget(c, idx // cols, idx % cols)
            self.all_cards.append(c)

            # List row
            r = AssetListRow(name, data)
            r.selectionChanged.connect(lambda _: self._update_sel_lbl())
            self._list_layout.insertWidget(self._list_layout.count() - 1, r)
            self.list_rows.append(r)

    # ─────────────────────── Filtering ───────────────────────────────

    def _apply_filter(self):
        txt = self._search.text().lower()
        tf  = self._type_cb.currentText()
        for c in self.all_cards:
            t = c.asset_data.get("type", "Other")
            c.setVisible(txt in c.name.lower() and (tf == "All" or t == tf))
        for r in self.list_rows:
            t = r.asset_data.get("type", "Other")
            r.setVisible(txt in r.name.lower() and (tf == "All" or t == tf))
        self._reflow_grid()

    # ─────────────────────── View switching ──────────────────────────

    def _set_view(self, mode):
        self.current_view = mode
        self._btn_grid.setChecked(mode == self.VIEW_GRID)
        self._btn_list.setChecked(mode == self.VIEW_LIST)
        vis = (mode == self.VIEW_GRID)
        self._size_lbl.setVisible(vis)
        self._size_sl.setVisible(vis)
        self.stack.setCurrentIndex(0 if mode == self.VIEW_GRID else 1)

    # ─────────────────────── Thumbnail size ──────────────────────────

    def _on_size_changed(self, val):
        self.icon_size = val
        for c in self.all_cards:
            c.update_thumb(val)
        self._reflow_grid()

    # ─────────────────────── Grid reflow ─────────────────────────────

    def _reflow_grid(self):
        """
        Re-populate the QGridLayout so visible cards fill the viewport
        width exactly, without horizontal scrolling or orphaned space.
        """
        vw = self._grid_scroll.viewport().width()
        if vw < 20:
            vw = self.width() - 40   # fallback before first show

        card_w = self.icon_size + _CARD_PAD * 2
        # subtract left+right margin (16 px), divide by cell width
        cols = max(1, (vw - 16) // (card_w + _GRID_SPACING))

        visible = [c for c in self.all_cards if c.isVisible()]

        # Remove every card from the layout (hidden ones stay hidden)
        for c in self.all_cards:
            self._grid_layout.removeWidget(c)

        # Re-insert only visible cards in correct grid positions
        for idx, c in enumerate(visible):
            self._grid_layout.addWidget(c, idx // cols, idx % cols)

    # ─────────────────────── Selection helpers ───────────────────────

    def _select_all_visible(self):
        for c in self.all_cards:
            if c.isVisible():
                c.set_selected(True)
        for r in self.list_rows:
            if r.isVisible():
                r.set_selected(True)
        self._update_sel_lbl()

    def _deselect_all(self):
        for c in self.all_cards:
            c.set_selected(False)
        for r in self.list_rows:
            r.set_selected(False)
        self._update_sel_lbl()

    # ─────────────────────── Import ──────────────────────────────────

    def _do_import(self):
        # Collect unique names (grid view takes priority for path resolution)
        seen  = {}
        for c in self.all_cards:
            if c.selected:
                seen[c.name] = c
        for r in self.list_rows:
            if r.selected and r.name not in seen:
                seen[r.name] = r

        if not seen:
            QtWidgets.QMessageBox.information(
                self, "Nothing selected",
                "Select at least one asset to import.")
            return

        method = self.method_combo.currentText()
        try:
            net = _get_lop_network()
        except Exception as e:
            QtWidgets.QMessageBox.critical(self, "LOP Network Error", str(e))
            return

        errors = []
        for name, widget in seen.items():
            try:
                path = widget.resolve_path()
                if path:
                    import_asset(path, name, method, net)
                else:
                    errors.append(f"Not found: {name}")
            except Exception as e:
                errors.append(f"{name}: {e}")

        if errors:
            QtWidgets.QMessageBox.warning(self, "Import Errors", "\n".join(errors))

        self._deselect_all()

    # ─────────────────────── Drag & Drop ─────────────────────────────

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        method = self.method_combo.currentText()
        for url in e.mimeData().urls():
            path = url.toLocalFile()
            ext  = os.path.splitext(path)[1].lower()
            if ext in USD_EXTENSIONS:
                name = os.path.splitext(os.path.basename(path))[0]
                try:
                    net = _get_lop_network()
                    import_asset(path, name, method, net)
                except Exception as ex:
                    QtWidgets.QMessageBox.warning(self, "Drop Error", str(ex))
            else:
                QtWidgets.QMessageBox.warning(
                    self, "Unsupported File",
                    f"{os.path.basename(path)}\n"
                    "Only .usda / .usdc / .usd / .usdz are supported.")

    # ─────────────────────── Resize / Show ───────────────────────────

    def showEvent(self, e):
        super().showEvent(e)
        # After window is shown, viewport geometry is valid — reflow once more
        QtCore.QTimer.singleShot(0, self._reflow_grid)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.current_view == self.VIEW_GRID:
            self._reflow_grid()


# ──────────────────────────── Entry Point ────────────────────────────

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