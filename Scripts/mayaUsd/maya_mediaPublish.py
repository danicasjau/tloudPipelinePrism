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
# Main UI Class
# ------------------------------
class TwoLoudShotExport(QtWidgets.QDialog):
    WINDOW_NAME = "2LOUD_shot_export"

    def __init__(self, parent=maya_main_window()):
        super().__init__(parent)

        self.setWindowTitle("2LOUD Shot Export")
        self.setMinimumWidth(500)
        self.setObjectName(self.WINDOW_NAME)

        self.paths = shotPathManager()
        self.paths.setPaths()

        self.build_ui()
        self.create_connections()
        self.refresh_selection()

        pcore.setActiveStyleSheet("maya")

    # --------------------------
    # UI
    # --------------------------
    def build_ui(self):
        main = QtWidgets.QVBoxLayout(self)

        # Title
        title = QtWidgets.QLabel("2LOUD Shot Export \n")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        main.addWidget(title)

        subtitle = QtWidgets.QLabel(f"Shot: {self.paths.shotName or '—'}")
        subtitle.setAlignment(QtCore.Qt.AlignLeft)
        subtitle.setStyleSheet("font-size:16px; font-weight:bold;")
        main.addWidget(subtitle)

        # ── Products ────────────────────────────────────────────────
        products_group = QtWidgets.QGroupBox("Products to Publish")
        products_layout = QtWidgets.QVBoxLayout(products_group)

        # Camera
        cam_row = QtWidgets.QHBoxLayout()
        self.cam_chk = QtWidgets.QCheckBox("Camera")
        self.cam_chk.setChecked(True)
        self.cam_chk.setStyleSheet("font-weight:bold;")
        cam_row.addWidget(self.cam_chk)
        cam_row.addStretch()
        products_layout.addLayout(cam_row)

        cam_options = QtWidgets.QHBoxLayout()
        cam_options.setContentsMargins(24, 0, 0, 0)
        self.cam_bake_chk   = QtWidgets.QCheckBox("Bake Camera")
        self.cam_bake_chk.setChecked(True)
        self.cam_abc_chk    = QtWidgets.QCheckBox("Export as Alembic")
        self.cam_abc_chk.setChecked(True)
        cam_options.addWidget(self.cam_bake_chk)
        cam_options.addWidget(self.cam_abc_chk)
        cam_options.addStretch()
        products_layout.addLayout(cam_options)

        products_layout.addSpacing(6)

        # Layout
        lay_row = QtWidgets.QHBoxLayout()
        self.lay_chk = QtWidgets.QCheckBox("Layout")
        self.lay_chk.setStyleSheet("font-weight:bold;")
        lay_row.addWidget(self.lay_chk)
        lay_row.addStretch()
        products_layout.addLayout(lay_row)

        lay_options = QtWidgets.QHBoxLayout()
        lay_options.setContentsMargins(24, 0, 0, 0)
        self.lay_abc_chk = QtWidgets.QCheckBox("Export as Alembic")
        self.lay_abc_chk.setChecked(True)
        self.lay_usd_chk = QtWidgets.QCheckBox("Export as USD")
        lay_options.addWidget(self.lay_abc_chk)
        lay_options.addWidget(self.lay_usd_chk)
        lay_options.addStretch()
        products_layout.addLayout(lay_options)

        products_layout.addSpacing(6)

        # Animation
        anim_row = QtWidgets.QHBoxLayout()
        self.anim_chk = QtWidgets.QCheckBox("Animation")
        self.anim_chk.setStyleSheet("font-weight:bold;")
        anim_row.addWidget(self.anim_chk)
        anim_row.addStretch()
        products_layout.addLayout(anim_row)

        anim_options = QtWidgets.QHBoxLayout()
        anim_options.setContentsMargins(24, 0, 0, 0)
        self.anim_abc_chk  = QtWidgets.QCheckBox("Export as Alembic")
        self.anim_abc_chk.setChecked(True)
        self.anim_fbx_chk  = QtWidgets.QCheckBox("Export as FBX")
        anim_options.addWidget(self.anim_abc_chk)
        anim_options.addWidget(self.anim_fbx_chk)
        anim_options.addStretch()
        products_layout.addLayout(anim_options)

        main.addWidget(products_group)

        # ── Selected Geometry ────────────────────────────────────────
        geo_group = QtWidgets.QGroupBox("Selected Geometry")
        geo_layout = QtWidgets.QVBoxLayout(geo_group)

        self.geo_list = QtWidgets.QListWidget()
        geo_layout.addWidget(self.geo_list)

        self.origin_btn = QtWidgets.QPushButton("Set Selected to World Origin")
        geo_layout.addWidget(self.origin_btn)

        main.addWidget(geo_group)

        # ── Publish Information ──────────────────────────────────────
        info = QtWidgets.QGroupBox("Publish Information")
        info_layout = QtWidgets.QFormLayout(info)

        self.lbl_shot_path  = QtWidgets.QLabel(f"{self.paths.shotPath or '—'}")
        self.lbl_shot_name  = QtWidgets.QLabel(f"{self.paths.shotName or '—'}")
        self.lbl_sequence   = QtWidgets.QLabel(f"{self.paths.sequenceName or '—'}")
        self.lbl_frame_in   = QtWidgets.QLabel("—")
        self.lbl_frame_out  = QtWidgets.QLabel("—")
        self.lbl_version    = QtWidgets.QLabel(f"{self.paths.version}")

        self.frame_range_combo = QtWidgets.QComboBox()
        self.frame_range_combo.addItems([
            "Scene Frame Range",
            "Shot Frame Range",
            "Custom Frame Range"
        ])
        self.frame_range_combo.setCurrentIndex(0)

        self.frame_range_start = QtWidgets.QSpinBox()
        self.frame_range_end = QtWidgets.QSpinBox()
        self.frame_range_start.setRange(-999999, 999999)
        self.frame_range_end.setRange(-999999, 999999)
        self.frame_range_start.setValue(1001)
        self.frame_range_end.setValue(1100)
        self.frame_range_start.setEnabled(False)
        self.frame_range_end.setEnabled(False)

        custom_range_widget = QtWidgets.QWidget()
        custom_range_layout = QtWidgets.QHBoxLayout(custom_range_widget)
        custom_range_layout.setContentsMargins(0, 0, 0, 0)
        custom_range_layout.setSpacing(6)
        custom_range_layout.addWidget(QtWidgets.QLabel("Start"))
        custom_range_layout.addWidget(self.frame_range_start)
        custom_range_layout.addWidget(QtWidgets.QLabel("End"))
        custom_range_layout.addWidget(self.frame_range_end)
        custom_range_layout.addStretch()
        custom_range_widget.setVisible(False)
        self.custom_range_widget = custom_range_widget

        self.lbl_geo_count   = QtWidgets.QLabel("0")
        self.lbl_faces_count = QtWidgets.QLabel("0")
        self.lbl_verts_count = QtWidgets.QLabel("0")

        info_layout.addRow("Publish Path:",  self.lbl_shot_path)
        info_layout.addRow("Shot Name:",     self.lbl_shot_name)
        info_layout.addRow("Sequence:",      self.lbl_sequence)
        info_layout.addRow("Desired Range:", self.frame_range_combo)
        info_layout.addRow("",               self.custom_range_widget)
        info_layout.addRow("Frame In:",      self.lbl_frame_in)
        info_layout.addRow("Frame Out:",     self.lbl_frame_out)
        info_layout.addRow("Next Version:",  self.lbl_version)
        info_layout.addRow("Geometries:",    self.lbl_geo_count)
        info_layout.addRow("Faces:",         self.lbl_faces_count)
        info_layout.addRow("Vertices:",      self.lbl_verts_count)

        main.addWidget(info)

        # ── Advanced (Collapsible) ───────────────────────────────────
        self.advanced_toggle = QtWidgets.QToolButton()
        self.advanced_toggle.setText("Advanced Options")
        self.advanced_toggle.setCheckable(True)
        self.advanced_toggle.setChecked(False)
        self.advanced_toggle.setArrowType(QtCore.Qt.RightArrow)
        main.addWidget(self.advanced_toggle)

        self.advanced_widget = QtWidgets.QWidget()
        adv_layout = QtWidgets.QVBoxLayout(self.advanced_widget)

        self.save_houdini_chk = QtWidgets.QCheckBox("Save Houdini File")
        self.save_houdini_chk.setChecked(True)
        adv_layout.addWidget(self.save_houdini_chk)

        self.advanced_widget.setVisible(False)
        main.addWidget(self.advanced_widget)

        # ── Publish ──────────────────────────────────────────────────
        self.publish_btn = QtWidgets.QPushButton("PUBLISH")
        self.publish_btn.setMinimumHeight(44)
        main.addWidget(self.publish_btn)

    # --------------------------
    # Connections
    # --------------------------
    def create_connections(self):
        self.origin_btn.clicked.connect(self.move_to_origin)
        self.publish_btn.clicked.connect(self.publish)
        self.advanced_toggle.toggled.connect(self.toggle_advanced)

        self.frame_range_combo.currentTextChanged.connect(self.on_frame_range_mode_changed)
        self.frame_range_start.valueChanged.connect(self.on_custom_frame_range_changed)
        self.frame_range_end.valueChanged.connect(self.on_custom_frame_range_changed)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh_selection)
        self.timer.start(600)

    def toggle_advanced(self, state):
        self.advanced_widget.setVisible(state)
        self.advanced_toggle.setArrowType(
            QtCore.Qt.DownArrow if state else QtCore.Qt.RightArrow
        )

    # --------------------------
    # Selection
    # --------------------------
    def refresh_selection(self):
        self.geo_list.clear()
        self.meshes = []

        selection = cmds.ls(selection=True, long=True) or []
        for node in selection:
            self.collect_meshes(node)

        self.meshes = sorted(set(self.meshes))
        self.populate_list()
        self.update_stats()
        self.update_frame_range_labels()

    def collect_meshes(self, node):
        if cmds.nodeType(node) == "transform":
            shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
            if any(cmds.nodeType(s) == "mesh" for s in shapes):
                self.meshes.append(node)

        for child in cmds.listRelatives(node, children=True, fullPath=True) or []:
            self.collect_meshes(child)

    def populate_list(self):
        self.geo_list.clear()
        for mesh in self.meshes:
            item = QtWidgets.QListWidgetItem(mesh)
            self.geo_list.addItem(item)

    # --------------------------
    # Stats
    # --------------------------
    def update_stats(self):
        geo = len(self.meshes)
        faces = verts = 0

        for mesh in self.meshes:
            faces += cmds.polyEvaluate(mesh, face=True)
            verts += cmds.polyEvaluate(mesh, vertex=True)

        self.lbl_geo_count.setText(str(geo))
        self.lbl_faces_count.setText(str(faces))
        self.lbl_verts_count.setText(str(verts))

    def on_frame_range_mode_changed(self, mode):
        is_custom = mode == "Custom Frame Range"
        self.custom_range_widget.setVisible(is_custom)
        self.frame_range_start.setEnabled(is_custom)
        self.frame_range_end.setEnabled(is_custom)
        self.update_frame_range_labels()

    def on_custom_frame_range_changed(self, value):
        if self.frame_range_combo.currentText() != "Custom Frame Range":
            return
        if self.frame_range_start.value() > self.frame_range_end.value():
            self.frame_range_end.setValue(self.frame_range_start.value())
        self.update_frame_range_labels()

    def get_scene_frame_range(self):
        try:
            start = int(cmds.playbackOptions(query=True, minTime=True))
            end = int(cmds.playbackOptions(query=True, maxTime=True))
        except Exception:
            start, end = 1001, 1100
        return start, end

    def get_shot_frame_range(self):
        if isinstance(self.paths.frameRange, (tuple, list)) and len(self.paths.frameRange) == 2:
            return self.paths.frameRange
        return 1001, 1100

    def update_frame_range_labels(self):
        mode = self.frame_range_combo.currentText()
        if mode == "Scene Frame Range":
            start, end = self.get_scene_frame_range()
        elif mode == "Shot Frame Range":
            start, end = self.get_shot_frame_range()
        else:
            start = self.frame_range_start.value()
            end = self.frame_range_end.value()
        self.lbl_frame_in.setText(str(start))
        self.lbl_frame_out.setText(str(end))
        self.desired_frame_range = (start, end)

    # --------------------------
    # Utility
    # --------------------------
    def move_to_origin(self):
        for mesh in self.meshes:
            cmds.xform(mesh, ws=True, t=(0, 0, 0))

    @staticmethod
    def get_relative_path(shot_path):
        pass

    def generateUniqueIdentifier(self):
        self.identifier = str(uuid.uuid4())
        return self.identifier

    # --------------------------
    # Export Methods
    # --------------------------
    def export_camera(self, camera_nodes, name, path):
        pass

    def export_layout(self, objects, name, path):
        pass

    def export_animation(self, objects, name, path):
        pass

    def export_alembic(self, objects, name, path, frame_range=(1001, 1100)):
        pass

    def export_fbx(self, objects, name, path):
        pass

    def export_usd(self, objects, name, path):
        pass

    # --------------------------
    # Houdini
    # --------------------------
    def generateUsd(self):
        pass

    # --------------------------
    # Publish
    # --------------------------
    def publish(self):
        pass

    def publish_camera(self):
        pass

    def publish_layout(self):
        pass

    def publish_animation(self):
        pass


# ------------------------------
# Launch
# ------------------------------
def show(_pcore=None):
    global pcore
    pcore = prismInit()

    if cmds.window(TwoLoudShotExport.WINDOW_NAME, exists=True):
        cmds.deleteUI(TwoLoudShotExport.WINDOW_NAME)
    TwoLoudShotExport().show()

if __name__ == "__main__":
    show()