# ///////////////////////////////////////////////////////////////////////////////////////
# maya_shotPublish - Maya shot publishing with USD export and timeline management
# by 2LOUD - Handles shot metadata, render layer export, and publishing workflow
# ///////////////////////////////////////////////////////////////////////////////////////
import os
from maya import cmds, mel
import re
import uuid
try:
    from PySide6 import QtWidgets, QtCore, QtGui
except:
    from PySide2 import QtWidgets, QtCore, QtGui

from shiboken6 import wrapInstance
import maya.OpenMayaUI as omui
import subprocess
import sys

# Import centralized variables
sys.path.append(r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\Plugins\tloudPipeline\Scripts")
import importlib
import Prism_tloudPipeline_Variables as Prism_tloudPipeline_Variables
importlib.reload(Prism_tloudPipeline_Variables)
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

pcore = None

def prismInit(prismArgs=["noUI"]):
    prismRoot = tVars.PRISM_ROOT

    import maya.cmds as cmds
    if cmds.about(batch=True):
        try:
            from PySide6 import QtWidgets
        except:
            from PySide2 import QtWidgets

        qapp = QtWidgets.QApplication.instance()
        if not isinstance(qapp, QtWidgets.QApplication):
            print("Cannot create Prism instance because no QApplication exists.")
            return

        if not qapp:
            QtWidgets.QApplication(sys.argv)

        prismArgs.append("noUI")

    scriptDir = os.path.join(prismRoot, "Scripts")
    if scriptDir not in sys.path:
        sys.path.append(scriptDir)

    import PrismCore
    global pcore
    pcore = PrismCore.PrismCore(app="Maya", prismArgs=prismArgs)
    return pcore


try:
    PROJECT_PATH = pcore.projectPath
except:
    PROJECT_PATH = r"P:\VFX_Project_30\2LOUD\Spotlight"


# ------------------------------
# Maya Main Window
# ------------------------------
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


# ------------------------------
# Path Manager
# ------------------------------
class shotPathManager:
    def __init__(self):
        self.shotName     = ""
        self.sequenceName = ""
        self.shotPath     = ""
        self.frameRange   = (1001, 1100)
        self.version      = "v0001"

    def getOwnShotName(self):
        pass

    def getSequenceName(self):
        pass

    def findShotWalk(self):
        pass

    def getFrameRange(self):
        pass

    def getShotVersion(self, product="camera"):
        pass

    def getShotPublishPath(self, product="camera"):
        pass

    def setPaths(self):
        pass


# ------------------------------
# Utility
# ------------------------------
def deleteFileFromPath(file_path):
    try:
        os.remove(file_path)
    except FileNotFoundError:
        print("File not found:", file_path)
    except PermissionError:
        print("No permission to delete:", file_path)


# ------------------------------
# Collapsible Section Widget
# ------------------------------
class CollapsibleSection(QtWidgets.QWidget):
    """A group box that can be collapsed/expanded via a toggle button."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        self._layout = QtWidgets.QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(2)

        # Header row
        header = QtWidgets.QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)

        self._toggle = QtWidgets.QToolButton()
        self._toggle.setCheckable(True)
        self._toggle.setChecked(True)
        self._toggle.setArrowType(QtCore.Qt.DownArrow)
        self._toggle.setStyleSheet("QToolButton { border: none; }")
        self._toggle.toggled.connect(self._on_toggle)

        self._title_label = QtWidgets.QLabel(f"<b>{title}</b>")
        self._title_label.setStyleSheet("font-size: 13px;")

        header.addWidget(self._toggle)
        header.addWidget(self._title_label)
        header.addStretch()

        header_widget = QtWidgets.QWidget()
        header_widget.setLayout(header)
        header_widget.setStyleSheet(
            "background-color: rgba(255,255,255,0.05);"
            "border-radius: 4px;"
            "padding: 2px 4px;"
        )

        self._layout.addWidget(header_widget)

        # Content area
        self._content = QtWidgets.QWidget()
        self._content_layout = QtWidgets.QVBoxLayout(self._content)
        self._content_layout.setContentsMargins(8, 4, 4, 4)
        self._content_layout.setSpacing(4)
        self._layout.addWidget(self._content)

    def _on_toggle(self, checked):
        self._content.setVisible(checked)
        self._toggle.setArrowType(
            QtCore.Qt.DownArrow if checked else QtCore.Qt.RightArrow
        )

    def addWidget(self, widget):
        self._content_layout.addWidget(widget)

    def addLayout(self, layout):
        self._content_layout.addLayout(layout)


# ------------------------------
# Export Row Widget
# Bundles: enable checkbox, label, pick button, "Set as Master" tick
# ------------------------------
class ExportRow(QtWidgets.QWidget):
    """
    A single row for an export slot:
      [✓ Enable]  [Label]  [field or list]  [Pick btn]  [Set as Master ✓]
    """
    def __init__(self, label, placeholder="—", multi=False, parent=None):
        super().__init__(parent)
        self._multi = multi

        root = QtWidgets.QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        self.enable_chk = QtWidgets.QCheckBox()
        self.enable_chk.setChecked(True)
        self.enable_chk.setFixedWidth(20)
        root.addWidget(self.enable_chk)

        lbl = QtWidgets.QLabel(label)
        lbl.setFixedWidth(130)
        lbl.setStyleSheet("font-weight: bold;")
        root.addWidget(lbl)

        if multi:
            self.list_widget = QtWidgets.QListWidget()
            self.list_widget.setFixedHeight(72)
            self.list_widget.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
            root.addWidget(self.list_widget, 1)
        else:
            self.field = QtWidgets.QLineEdit()
            self.field.setPlaceholderText(placeholder)
            self.field.setReadOnly(True)
            root.addWidget(self.field, 1)

        self.pick_btn = QtWidgets.QPushButton("Pick")
        self.pick_btn.setFixedWidth(48)
        root.addWidget(self.pick_btn)

        if multi:
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setFixedWidth(48)
            root.addWidget(self.clear_btn)
            self.clear_btn.clicked.connect(self._clear_list)

        self.master_chk = QtWidgets.QCheckBox("Master")
        self.master_chk.setToolTip("Set this export as the master version")
        root.addWidget(self.master_chk)

        # Wire enable checkbox to disable sub-widgets
        self.enable_chk.toggled.connect(self._on_enable_toggled)

    def _on_enable_toggled(self, enabled):
        if self._multi:
            self.list_widget.setEnabled(enabled)
        else:
            self.field.setEnabled(enabled)
        self.pick_btn.setEnabled(enabled)
        self.master_chk.setEnabled(enabled)
        if self._multi and hasattr(self, "clear_btn"):
            self.clear_btn.setEnabled(enabled)

    def _clear_list(self):
        if self._multi:
            self.list_widget.clear()

    def is_enabled(self):
        return self.enable_chk.isChecked()

    def is_master(self):
        return self.master_chk.isChecked()

    def get_value(self):
        if self._multi:
            return [self.list_widget.item(i).text() for i in range(self.list_widget.count())]
        return self.field.text()

    def set_value(self, text):
        if not self._multi:
            self.field.setText(text)

    def add_item(self, text):
        if self._multi:
            existing = [self.list_widget.item(i).text() for i in range(self.list_widget.count())]
            if text not in existing:
                self.list_widget.addItem(text)


# ------------------------------
# Main UI Class
# ------------------------------
class TwoLoudShotExport(QtWidgets.QDialog):
    WINDOW_NAME = "2LOUD_shot_export"

    def __init__(self, parent=maya_main_window()):
        super().__init__(parent)

        self.setWindowTitle("2LOUD Shot Export")
        self.setMinimumWidth(620)
        self.setObjectName(self.WINDOW_NAME)

        self.paths = shotPathManager()
        self.paths.setPaths()

        self._build_ui()
        self._create_connections()
        self._update_frame_range_labels()

        pcore.setActiveStyleSheet("maya")

    # ─────────────────────────────────────────────
    # UI Build
    # ─────────────────────────────────────────────
    def _build_ui(self):
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)

        container = QtWidgets.QWidget()
        main = QtWidgets.QVBoxLayout(container)
        main.setSpacing(10)
        main.setContentsMargins(12, 12, 12, 12)
        scroll.setWidget(container)

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # ── Title ────────────────────────────────────────────────────
        title = QtWidgets.QLabel("2LOUD Shot Export")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size: 22px; font-weight: bold; padding: 6px 0;")
        main.addWidget(title)

        subtitle = QtWidgets.QLabel(f"Shot: {self.paths.shotName or '—'}")
        subtitle.setStyleSheet("font-size: 14px; font-weight: bold; color: #aaaaaa;")
        main.addWidget(subtitle)

        # ── Product Name ─────────────────────────────────────────────
        prod_group = QtWidgets.QGroupBox("Product")
        prod_layout = QtWidgets.QHBoxLayout(prod_group)
        prod_layout.addWidget(QtWidgets.QLabel("Product Name:"))
        self.product_name_edit = QtWidgets.QLineEdit()
        self.product_name_edit.setPlaceholderText("e.g.  camera  /  anim  /  layout")
        self.product_name_edit.setText("camera")
        prod_layout.addWidget(self.product_name_edit, 1)
        main.addWidget(prod_group)

        # ── Export Sections ──────────────────────────────────────────
        exports_group = QtWidgets.QGroupBox("Exports")
        exports_vbox = QtWidgets.QVBoxLayout(exports_group)
        exports_vbox.setSpacing(8)

        # --- Camera ---
        cam_section = CollapsibleSection("Camera")
        self.camera_row = ExportRow("Camera:", placeholder="No camera selected", multi=False)
        self.camera_row.pick_btn.clicked.connect(self._pick_camera)
        self.camera_bake_chk  = QtWidgets.QCheckBox("Bake Camera")
        self.camera_bake_chk.setChecked(True)
        self.camera_abc_chk   = QtWidgets.QCheckBox("Export as Alembic")
        self.camera_abc_chk.setChecked(True)
        cam_opts = QtWidgets.QHBoxLayout()
        cam_opts.setContentsMargins(156, 0, 0, 0)
        cam_opts.addWidget(self.camera_bake_chk)
        cam_opts.addWidget(self.camera_abc_chk)
        cam_opts.addStretch()
        cam_section.addWidget(self.camera_row)
        cam_section.addLayout(cam_opts)
        exports_vbox.addWidget(cam_section)

        _div1 = QtWidgets.QFrame()
        _div1.setFrameShape(QtWidgets.QFrame.HLine)
        _div1.setStyleSheet("color: rgba(255,255,255,0.1);")
        exports_vbox.addWidget(_div1)

        # --- Characters Animation ---
        char_section = CollapsibleSection("Characters Animation")
        self.chars_row = ExportRow("Characters:", multi=True)
        self.chars_row.pick_btn.setToolTip("Add selected scene nodes as characters")
        self.chars_row.pick_btn.clicked.connect(
            lambda: self._pick_into_row(self.chars_row)
        )
        chars_opts = QtWidgets.QHBoxLayout()
        chars_opts.setContentsMargins(156, 0, 0, 0)
        self.chars_abc_chk = QtWidgets.QCheckBox("Export as Alembic")
        self.chars_abc_chk.setChecked(True)
        self.chars_fbx_chk = QtWidgets.QCheckBox("Export as FBX")
        chars_opts.addWidget(self.chars_abc_chk)
        chars_opts.addWidget(self.chars_fbx_chk)
        chars_opts.addStretch()
        char_section.addWidget(self.chars_row)
        char_section.addLayout(chars_opts)
        exports_vbox.addWidget(char_section)

        _div2 = QtWidgets.QFrame()
        _div2.setFrameShape(QtWidgets.QFrame.HLine)
        _div2.setStyleSheet("color: rgba(255,255,255,0.1);")
        exports_vbox.addWidget(_div2)

        # --- Extra Animation ---
        extra_section = CollapsibleSection("Extra Animation")
        self.extra_row = ExportRow("Extra Objects:", multi=True)
        self.extra_row.pick_btn.setToolTip("Add selected scene nodes as extra animated objects")
        self.extra_row.pick_btn.clicked.connect(
            lambda: self._pick_into_row(self.extra_row)
        )
        extra_opts = QtWidgets.QHBoxLayout()
        extra_opts.setContentsMargins(156, 0, 0, 0)
        self.extra_abc_chk = QtWidgets.QCheckBox("Export as Alembic")
        self.extra_abc_chk.setChecked(True)
        self.extra_fbx_chk = QtWidgets.QCheckBox("Export as FBX")
        extra_opts.addWidget(self.extra_abc_chk)
        extra_opts.addWidget(self.extra_fbx_chk)
        extra_opts.addStretch()
        extra_section.addWidget(self.extra_row)
        extra_section.addLayout(extra_opts)
        exports_vbox.addWidget(extra_section)

        _div3 = QtWidgets.QFrame()
        _div3.setFrameShape(QtWidgets.QFrame.HLine)
        _div3.setStyleSheet("color: rgba(255,255,255,0.1);")
        exports_vbox.addWidget(_div3)

        # --- Scene Assembly ---
        scene_section = CollapsibleSection("Scene Assembly")
        scene_info = QtWidgets.QLabel(
            "Exports only the delta / overrides relative to the master assembly."
        )
        scene_info.setStyleSheet("color: #888888; font-style: italic; font-size: 11px;")
        scene_info.setWordWrap(True)
        self.scene_row = ExportRow("Assembly Root:", multi=True)
        self.scene_row.pick_btn.setToolTip("Add selected assembly roots to export")
        self.scene_row.pick_btn.clicked.connect(
            lambda: self._pick_into_row(self.scene_row)
        )
        scene_opts = QtWidgets.QHBoxLayout()
        scene_opts.setContentsMargins(156, 0, 0, 0)
        self.scene_usd_chk = QtWidgets.QCheckBox("Export as USD")
        self.scene_usd_chk.setChecked(True)
        self.scene_abc_chk = QtWidgets.QCheckBox("Export as Alembic")
        scene_opts.addWidget(self.scene_usd_chk)
        scene_opts.addWidget(self.scene_abc_chk)
        scene_opts.addStretch()
        scene_section.addWidget(scene_info)
        scene_section.addWidget(self.scene_row)
        scene_section.addLayout(scene_opts)
        exports_vbox.addWidget(scene_section)

        _div4 = QtWidgets.QFrame()
        _div4.setFrameShape(QtWidgets.QFrame.HLine)
        _div4.setStyleSheet("color: rgba(255,255,255,0.1);")
        exports_vbox.addWidget(_div4)

        # --- Dynamic Objects ---
        dyn_section = CollapsibleSection("Dynamic Objects")
        self.dyn_row = ExportRow("Dynamic Objects:", multi=True)
        self.dyn_row.pick_btn.setToolTip("Add selected dynamic / simulated objects")
        self.dyn_row.pick_btn.clicked.connect(
            lambda: self._pick_into_row(self.dyn_row)
        )
        dyn_opts = QtWidgets.QHBoxLayout()
        dyn_opts.setContentsMargins(156, 0, 0, 0)
        self.dyn_abc_chk = QtWidgets.QCheckBox("Export as Alembic")
        self.dyn_abc_chk.setChecked(True)
        self.dyn_usd_chk = QtWidgets.QCheckBox("Export as USD")
        dyn_opts.addWidget(self.dyn_abc_chk)
        dyn_opts.addWidget(self.dyn_usd_chk)
        dyn_opts.addStretch()
        dyn_section.addWidget(self.dyn_row)
        dyn_section.addLayout(dyn_opts)
        exports_vbox.addWidget(dyn_section)

        main.addWidget(exports_group)

        # ── Publish Information ──────────────────────────────────────
        info_group = QtWidgets.QGroupBox("Publish Information")
        info_form = QtWidgets.QFormLayout(info_group)
        info_form.setLabelAlignment(QtCore.Qt.AlignRight)

        self.lbl_shot_path = QtWidgets.QLabel(self.paths.shotPath or "—")
        self.lbl_shot_name = QtWidgets.QLabel(self.paths.shotName or "—")
        self.lbl_sequence  = QtWidgets.QLabel(self.paths.sequenceName or "—")
        self.lbl_version   = QtWidgets.QLabel(self.paths.version)

        info_form.addRow("Publish Path:", self.lbl_shot_path)
        info_form.addRow("Shot Name:",    self.lbl_shot_name)
        info_form.addRow("Sequence:",     self.lbl_sequence)
        info_form.addRow("Next Version:", self.lbl_version)

        # Frame range mode
        self.frame_range_combo = QtWidgets.QComboBox()
        self.frame_range_combo.addItems([
            "Scene Frame Range",
            "Shot Frame Range",
            "Custom Frame Range",
        ])
        info_form.addRow("Frame Range:", self.frame_range_combo)

        # Inline start / end always visible, editable in Custom mode
        frame_range_row = QtWidgets.QHBoxLayout()
        frame_range_row.setSpacing(6)

        frame_range_row.addWidget(QtWidgets.QLabel("In:"))
        self.frame_in_spin = QtWidgets.QSpinBox()
        self.frame_in_spin.setRange(-999999, 999999)
        self.frame_in_spin.setValue(1001)
        self.frame_in_spin.setMinimumWidth(80)
        frame_range_row.addWidget(self.frame_in_spin)

        frame_range_row.addSpacing(12)
        frame_range_row.addWidget(QtWidgets.QLabel("Out:"))
        self.frame_out_spin = QtWidgets.QSpinBox()
        self.frame_out_spin.setRange(-999999, 999999)
        self.frame_out_spin.setValue(1100)
        self.frame_out_spin.setMinimumWidth(80)
        frame_range_row.addWidget(self.frame_out_spin)

        frame_range_row.addStretch()
        info_form.addRow("Frames:", frame_range_row)

        main.addWidget(info_group)

        # ── Render Playblasts ────────────────────────────────────────
        playblast_group = QtWidgets.QGroupBox("Render Playblasts")
        playblast_group.setCheckable(True)
        playblast_group.setChecked(False)
        self.playblast_group = playblast_group

        pb_main = QtWidgets.QVBoxLayout(playblast_group)
        pb_form = QtWidgets.QFormLayout()
        pb_form.setLabelAlignment(QtCore.Qt.AlignRight)

        # Resolution
        res_row = QtWidgets.QHBoxLayout()
        self.pb_res_width = QtWidgets.QSpinBox()
        self.pb_res_width.setRange(1, 7680)
        self.pb_res_width.setValue(1920)
        self.pb_res_height = QtWidgets.QSpinBox()
        self.pb_res_height.setRange(1, 4320)
        self.pb_res_height.setValue(1080)
        res_row.addWidget(self.pb_res_width)
        res_row.addWidget(QtWidgets.QLabel("×"))
        res_row.addWidget(self.pb_res_height)

        res_presets = QtWidgets.QComboBox()
        res_presets.addItems(["1920×1080", "1280×720", "3840×2160", "2048×858"])
        res_presets.currentTextChanged.connect(self._apply_res_preset)
        res_row.addWidget(res_presets)
        res_row.addStretch()
        pb_form.addRow("Resolution:", res_row)

        # FPS
        self.pb_fps_spin = QtWidgets.QDoubleSpinBox()
        self.pb_fps_spin.setRange(1.0, 240.0)
        self.pb_fps_spin.setValue(24.0)
        self.pb_fps_spin.setSingleStep(1.0)
        pb_form.addRow("FPS:", self.pb_fps_spin)

        # Frame range (independent from main export range)
        pb_fr_row = QtWidgets.QHBoxLayout()
        pb_fr_row.setSpacing(6)
        pb_fr_row.addWidget(QtWidgets.QLabel("In:"))
        self.pb_frame_in = QtWidgets.QSpinBox()
        self.pb_frame_in.setRange(-999999, 999999)
        self.pb_frame_in.setValue(1001)
        pb_fr_row.addWidget(self.pb_frame_in)
        pb_fr_row.addSpacing(12)
        pb_fr_row.addWidget(QtWidgets.QLabel("Out:"))
        self.pb_frame_out = QtWidgets.QSpinBox()
        self.pb_frame_out.setRange(-999999, 999999)
        self.pb_frame_out.setValue(1100)
        pb_fr_row.addWidget(self.pb_frame_out)
        pb_fr_row.addStretch()
        pb_form.addRow("Frame Range:", pb_fr_row)

        # Lights
        self.pb_lights_chk = QtWidgets.QCheckBox("Enable scene lights during playblast")
        self.pb_lights_chk.setChecked(True)
        pb_form.addRow("Lights:", self.pb_lights_chk)

        pb_main.addLayout(pb_form)
        main.addWidget(playblast_group)

        # ── Advanced (Collapsible) ───────────────────────────────────
        self.advanced_toggle = QtWidgets.QToolButton()
        self.advanced_toggle.setText("  Advanced Options")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setChecked(False)
        self.advanced_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.advanced_toggle.setStyleSheet(
            "QToolButton { border: none; font-weight: bold; font-size: 12px; }"
        )
        main.addWidget(self.advanced_toggle)

        self.advanced_widget = QtWidgets.QWidget()
        adv_layout = QtWidgets.QVBoxLayout(self.advanced_widget)
        adv_layout.setContentsMargins(12, 0, 0, 0)

        self.save_houdini_chk = QtWidgets.QCheckBox("Save Houdini File after publish")
        self.save_houdini_chk.setChecked(True)
        adv_layout.addWidget(self.save_houdini_chk)

        self.advanced_widget.setVisible(False)
        main.addWidget(self.advanced_widget)

        # ── Publish Button ───────────────────────────────────────────
        self.publish_btn = QtWidgets.QPushButton("PUBLISH")
        self.publish_btn.setMinimumHeight(48)
        self.publish_btn.setStyleSheet(
            "QPushButton {"
            "  font-size: 16px; font-weight: bold; letter-spacing: 2px;"
            "  background-color: #1e6fa8; color: white; border-radius: 4px;"
            "}"
            "QPushButton:hover { background-color: #2484c8; }"
            "QPushButton:pressed { background-color: #155580; }"
        )
        main.addWidget(self.publish_btn)
        main.addStretch()

    # ─────────────────────────────────────────────
    # Connections
    # ─────────────────────────────────────────────
    def _create_connections(self):
        self.publish_btn.clicked.connect(self.publish)
        self.advanced_toggle.toggled.connect(self._toggle_advanced)
        self.frame_range_combo.currentTextChanged.connect(self._on_frame_range_mode_changed)
        self.frame_in_spin.valueChanged.connect(self._guard_frame_range)
        self.frame_out_spin.valueChanged.connect(self._guard_frame_range)

    def _toggle_advanced(self, state):
        self.advanced_widget.setVisible(state)
        self.advanced_toggle.setArrowType(
            QtCore.Qt.DownArrow if state else QtCore.Qt.RightArrow
        )

    # ─────────────────────────────────────────────
    # Frame Range
    # ─────────────────────────────────────────────
    def _on_frame_range_mode_changed(self, mode):
        is_custom = mode == "Custom Frame Range"
        self.frame_in_spin.setReadOnly(not is_custom)
        self.frame_out_spin.setReadOnly(not is_custom)
        self.frame_in_spin.setButtonSymbols(
            QtWidgets.QAbstractSpinBox.UpDownArrows if is_custom
            else QtWidgets.QAbstractSpinBox.NoButtons
        )
        self.frame_out_spin.setButtonSymbols(
            QtWidgets.QAbstractSpinBox.UpDownArrows if is_custom
            else QtWidgets.QAbstractSpinBox.NoButtons
        )
        self._update_frame_range_labels()

    def _update_frame_range_labels(self):
        mode = self.frame_range_combo.currentText()
        if mode == "Scene Frame Range":
            start, end = self._get_scene_frame_range()
        elif mode == "Shot Frame Range":
            start, end = self._get_shot_frame_range()
        else:
            return  # custom: user drives the spinboxes directly

        self.frame_in_spin.blockSignals(True)
        self.frame_out_spin.blockSignals(True)
        self.frame_in_spin.setValue(start)
        self.frame_out_spin.setValue(end)
        self.frame_in_spin.blockSignals(False)
        self.frame_out_spin.blockSignals(False)

    def _guard_frame_range(self):
        if self.frame_in_spin.value() > self.frame_out_spin.value():
            self.frame_out_spin.setValue(self.frame_in_spin.value())

    def _get_scene_frame_range(self):
        try:
            start = int(cmds.playbackOptions(q=True, minTime=True))
            end   = int(cmds.playbackOptions(q=True, maxTime=True))
        except Exception:
            start, end = 1001, 1100
        return start, end

    def _get_shot_frame_range(self):
        fr = self.paths.frameRange
        if isinstance(fr, (tuple, list)) and len(fr) == 2:
            return fr
        return 1001, 1100

    def get_export_frame_range(self):
        return self.frame_in_spin.value(), self.frame_out_spin.value()

    # ─────────────────────────────────────────────
    # Picking helpers
    # ─────────────────────────────────────────────
    def _pick_camera(self):
        """Pick first selected camera (or camera shape parent) from Maya selection."""
        cameras = []
        for node in cmds.ls(selection=True, long=True) or []:
            if cmds.nodeType(node) == "camera":
                parent = cmds.listRelatives(node, parent=True, fullPath=True)
                cameras.append(parent[0] if parent else node)
            elif cmds.nodeType(node) == "transform":
                shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
                if any(cmds.nodeType(s) == "camera" for s in shapes):
                    cameras.append(node)

        if cameras:
            self.camera_row.set_value(cameras[0])
        else:
            QtWidgets.QMessageBox.warning(
                self, "No Camera Selected",
                "Please select a camera transform or shape in the scene."
            )

    def _pick_into_row(self, row: ExportRow):
        """Add all selected Maya nodes (transforms with mesh or any transform) into a multi row."""
        sel = cmds.ls(selection=True, long=True) or []
        added = 0
        for node in sel:
            row.add_item(node)
            added += 1
        if not added:
            QtWidgets.QMessageBox.warning(
                self, "Nothing Selected",
                "Please select scene objects first."
            )

    # ─────────────────────────────────────────────
    # Playblast resolution preset
    # ─────────────────────────────────────────────
    def _apply_res_preset(self, text):
        parts = text.split("×")
        if len(parts) == 2:
            try:
                self.pb_res_width.setValue(int(parts[0]))
                self.pb_res_height.setValue(int(parts[1]))
            except ValueError:
                pass

    # ─────────────────────────────────────────────
    # Export Methods (implement as needed)
    # ─────────────────────────────────────────────
    def export_camera(self, camera_node, name, path, frame_range=(1001, 1100), bake=True, as_abc=True):
        pass

    def export_characters(self, objects, name, path, frame_range=(1001, 1100), as_abc=True, as_fbx=False):
        pass

    def export_extra_anim(self, objects, name, path, frame_range=(1001, 1100), as_abc=True, as_fbx=False):
        pass

    def export_scene_assembly(self, objects, name, path, as_usd=True, as_abc=False):
        """Export only delta/override data relative to the master assembly."""
        pass

    def export_dynamic_objects(self, objects, name, path, as_abc=True, as_usd=False):
        pass

    def export_alembic(self, objects, name, path, frame_range=(1001, 1100)):
        pass

    def export_fbx(self, objects, name, path, frame_range=(1001, 1100)):
        pass

    def export_usd(self, objects, name, path):
        pass

    def render_playblast(self, frame_range, resolution, fps, lights_on):
        pass

    # ─────────────────────────────────────────────
    # Publish
    # ─────────────────────────────────────────────
    def publish(self):
        frame_range = self.get_export_frame_range()
        product     = self.product_name_edit.text().strip() or "export"

        errors = []

        # Camera
        if self.camera_row.is_enabled():
            cam = self.camera_row.get_value()
            if not cam:
                errors.append("Camera: no camera selected.")
            else:
                path = self.paths.getShotPublishPath(product="camera")
                self.export_camera(
                    cam, product, path,
                    frame_range=frame_range,
                    bake=self.camera_bake_chk.isChecked(),
                    as_abc=self.camera_abc_chk.isChecked(),
                )

        # Characters
        if self.chars_row.is_enabled():
            chars = self.chars_row.get_value()
            if not chars:
                errors.append("Characters Animation: no objects selected.")
            else:
                path = self.paths.getShotPublishPath(product="chars")
                self.export_characters(
                    chars, product, path, frame_range=frame_range,
                    as_abc=self.chars_abc_chk.isChecked(),
                    as_fbx=self.chars_fbx_chk.isChecked(),
                )

        # Extra Animation
        if self.extra_row.is_enabled():
            extra = self.extra_row.get_value()
            if not extra:
                errors.append("Extra Animation: no objects selected.")
            else:
                path = self.paths.getShotPublishPath(product="extra")
                self.export_extra_anim(
                    extra, product, path, frame_range=frame_range,
                    as_abc=self.extra_abc_chk.isChecked(),
                    as_fbx=self.extra_fbx_chk.isChecked(),
                )

        # Scene Assembly
        if self.scene_row.is_enabled():
            assembly = self.scene_row.get_value()
            if not assembly:
                errors.append("Scene Assembly: no assembly roots selected.")
            else:
                path = self.paths.getShotPublishPath(product="assembly")
                self.export_scene_assembly(
                    assembly, product, path,
                    as_usd=self.scene_usd_chk.isChecked(),
                    as_abc=self.scene_abc_chk.isChecked(),
                )

        # Dynamic Objects
        if self.dyn_row.is_enabled():
            dyn = self.dyn_row.get_value()
            if not dyn:
                errors.append("Dynamic Objects: no objects selected.")
            else:
                path = self.paths.getShotPublishPath(product="dynamics")
                self.export_dynamic_objects(
                    dyn, product, path,
                    as_abc=self.dyn_abc_chk.isChecked(),
                    as_usd=self.dyn_usd_chk.isChecked(),
                )

        # Playblast
        if self.playblast_group.isChecked():
            pb_range = (self.pb_frame_in.value(), self.pb_frame_out.value())
            resolution = (self.pb_res_width.value(), self.pb_res_height.value())
            fps        = self.pb_fps_spin.value()
            lights_on  = self.pb_lights_chk.isChecked()
            self.render_playblast(pb_range, resolution, fps, lights_on)

        # Report errors
        if errors:
            msg = "Some exports were skipped:\n\n" + "\n".join(f"• {e}" for e in errors)
            QtWidgets.QMessageBox.warning(self, "Publish Warnings", msg)
        else:
            QtWidgets.QMessageBox.information(self, "Publish Complete", "All selected exports finished successfully.")


# ------------------------------
# Launch
# ------------------------------
def show(_pcore=None):
    global pcore
    pcore = prismInit()

    if cmds.window(TwoLoudShotExport.WINDOW_NAME, exists=True):
        cmds.deleteUI(TwoLoudShotExport.WINDOW_NAME)
    TwoLoudShotExport().show()

show()