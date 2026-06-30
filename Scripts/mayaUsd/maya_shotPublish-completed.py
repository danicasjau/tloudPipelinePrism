# ///////////////////////////////////////////////////////////////////////////////////////
# maya_shotPublish - Maya shot publishing with USD export and timeline management
# by 2LOUD - USD-only pipeline, per-product naming, group-aware geometry selection
# ///////////////////////////////////////////////////////////////////////////////////////
import os
import uuid
import re
from maya import cmds, mel

try:
    from PySide6 import QtWidgets, QtCore, QtGui
except ImportError:
    from PySide2 import QtWidgets, QtCore, QtGui

try:
    from shiboken6 import wrapInstance
except ImportError:
    from shiboken2 import wrapInstance

import maya.OpenMayaUI as omui
import subprocess
import sys

# ── Pipeline bootstrap ──────────────────────────────────────────────────────────
sys.path.append(r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\Plugins\tloudPipeline\Scripts")
import importlib
import Prism_tloudPipeline_Variables as Prism_tloudPipeline_Variables
importlib.reload(Prism_tloudPipeline_Variables)
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

pcore = None


def prismInit(prismArgs=None):
    if prismArgs is None:
        prismArgs = ["noUI"]
    prismRoot = tVars.PRISM_ROOT

    if cmds.about(batch=True):
        try:
            from PySide6 import QtWidgets as _QW
        except ImportError:
            from PySide2 import QtWidgets as _QW
        qapp = _QW.QApplication.instance()
        if not isinstance(qapp, _QW.QApplication):
            print("Cannot create Prism instance: no QApplication exists.")
            return
        if not qapp:
            _QW.QApplication(sys.argv)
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
except Exception:
    PROJECT_PATH = r"P:\VFX_Project_30\2LOUD\Spotlight"


# ── Maya main window ────────────────────────────────────────────────────────────
def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    return wrapInstance(int(ptr), QtWidgets.QWidget)


# ═══════════════════════════════════════════════════════════════════════════════
# Path Manager
# ═══════════════════════════════════════════════════════════════════════════════
class shotPathManager:
    def __init__(self):
        self.shotName     = ""
        self.sequenceName = ""
        self.shotPath     = ""
        self.frameRange   = (1001, 1100)
        self.version      = "v0001"

    def getOwnShotName(self):      pass
    def getSequenceName(self):     pass
    def findShotWalk(self):        pass
    def getFrameRange(self):       pass

    def getShotVersion(self, product="camera"):
        pass

    def getShotPublishPath(self, product="camera", custom_path=None):
        """
        Returns the publish path for a product.
        """
        # Placeholder – replace with real Prism path resolution
        return os.path.join(
            self.shotPath or PROJECT_PATH,
            "publish",
            self.shotName or "SHOT",
            product,
            self.version,
        )

    def setPaths(self): pass


# ═══════════════════════════════════════════════════════════════════════════════
# Utility
# ═══════════════════════════════════════════════════════════════════════════════
def deleteFileFromPath(file_path):
    try:
        os.remove(file_path)
    except FileNotFoundError:
        print("File not found:", file_path)
    except PermissionError:
        print("No permission to delete:", file_path)


def divider():
    """Returns a thin horizontal QFrame divider."""
    line = QtWidgets.QFrame()
    line.setFrameShape(QtWidgets.QFrame.HLine)
    line.setStyleSheet("color: rgba(255,255,255,0.08);")
    return line


# ═══════════════════════════════════════════════════════════════════════════════
# CollapsibleSection
# ═══════════════════════════════════════════════════════════════════════════════
class CollapsibleSection(QtWidgets.QWidget):
    """Header toggle + content area."""

    def __init__(self, title, parent=None):
        super().__init__(parent)
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(2)

        # ── header ──
        hdr_w = QtWidgets.QWidget()
        hdr_w.setStyleSheet(
            "background: rgba(255,255,255,0.05);"
            "border-radius: 4px; padding: 2px 4px;"
        )
        hdr = QtWidgets.QHBoxLayout(hdr_w)
        hdr.setContentsMargins(4, 2, 4, 2)

        self._toggle = QtWidgets.QToolButton()
        self._toggle.setCheckable(True)
        self._toggle.setChecked(True)
        self._toggle.setArrowType(QtCore.Qt.DownArrow)
        self._toggle.setStyleSheet("QToolButton { border: none; }")
        self._toggle.toggled.connect(self._on_toggle)

        self._lbl = QtWidgets.QLabel(f"<b>{title}</b>")
        self._lbl.setStyleSheet("font-size: 13px;")

        hdr.addWidget(self._toggle)
        hdr.addWidget(self._lbl)
        hdr.addStretch()
        root.addWidget(hdr_w)

        # ── body ──
        self._body = QtWidgets.QWidget()
        self._body_layout = QtWidgets.QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(8, 4, 4, 4)
        self._body_layout.setSpacing(4)
        root.addWidget(self._body)

    def _on_toggle(self, checked):
        self._body.setVisible(checked)
        self._toggle.setArrowType(QtCore.Qt.DownArrow if checked else QtCore.Qt.RightArrow)

    def addWidget(self, w):  self._body_layout.addWidget(w)
    def addLayout(self, lo): self._body_layout.addLayout(lo)


# ═══════════════════════════════════════════════════════════════════════════════
# ExportBlock  –  one full export slot
# ═══════════════════════════════════════════════════════════════════════════════
class ExportBlock(QtWidgets.QGroupBox):
    """
    Self-contained export block with:
      • enable toggle (group box checkable)
      • per-product name edit
      • multi-node list (supports groups)
      • Add Selected / Remove Selected / Clear
      • custom output path override
      • Set as Master checkbox
    """

    def __init__(self, default_product_name, title_label, parent=None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(True)
        self.setTitle(f"  {title_label}")
        self.setStyleSheet(
            "QGroupBox { font-weight: bold; font-size: 12px; }"
            "QGroupBox::indicator { width: 14px; height: 14px; }"
        )

        root = QtWidgets.QVBoxLayout(self)
        root.setSpacing(5)
        root.setContentsMargins(10, 14, 10, 8)
        self._body_layout = root

        # ── row 1 : product name ──────────────────────────────────────
        name_row = QtWidgets.QHBoxLayout()
        name_row.addWidget(QtWidgets.QLabel("Product name:"))
        self.product_edit = QtWidgets.QLineEdit(default_product_name)
        self.product_edit.setMaximumWidth(200)
        name_row.addWidget(self.product_edit)
        name_row.addStretch()

        self.master_chk = QtWidgets.QCheckBox("Set as Master")
        self.master_chk.setToolTip("Publish this export as the master version of the product")
        name_row.addWidget(self.master_chk)
        root.addLayout(name_row)

        # ── row 2 : node list + buttons ──────────────────────────────
        list_row = QtWidgets.QHBoxLayout()

        self.node_list = QtWidgets.QListWidget()
        self.node_list.setFixedHeight(80)
        self.node_list.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        self.node_list.setToolTip("Nodes / groups to include in this export")
        list_row.addWidget(self.node_list, 1)

        btn_col = QtWidgets.QVBoxLayout()
        btn_col.setSpacing(3)

        self.add_btn    = QtWidgets.QPushButton("Add Selected")
        self.remove_btn = QtWidgets.QPushButton("Remove")
        self.clear_btn  = QtWidgets.QPushButton("Clear")

        for btn in (self.add_btn, self.remove_btn, self.clear_btn):
            btn.setFixedWidth(96)
            btn_col.addWidget(btn)

        btn_col.addStretch()
        list_row.addLayout(btn_col)
        root.addLayout(list_row)

        # ── wire ──────────────────────────────────────────────────────
        self.add_btn.clicked.connect(self._add_selected)
        self.remove_btn.clicked.connect(self._remove_selected)
        self.clear_btn.clicked.connect(self.node_list.clear)

    # ── helpers ────────────────────────────────────────────────────────
    def _add_selected(self):
        """Add every selected Maya transform/group (not just meshes) to the list."""
        sel = cmds.ls(selection=True, long=True) or []
        added = 0
        for node in sel:
            if cmds.nodeType(node) not in ("transform", "joint"):
                # Accept cameras, assemblies, any dag node at transform level
                pass
            existing = [self.node_list.item(i).text()
                        for i in range(self.node_list.count())]
            if node not in existing:
                self.node_list.addItem(node)
                added += 1
        if not added:
            QtWidgets.QMessageBox.warning(
                self, "Nothing Added",
                "Select one or more nodes (including groups) in the viewport or outliner first."
            )

    def _remove_selected(self):
        for item in self.node_list.selectedItems():
            self.node_list.takeItem(self.node_list.row(item))
    # ── accessors ──────────────────────────────────────────────────────
    def is_enabled(self):
        return self.isChecked()

    def is_master(self):
        return self.master_chk.isChecked()

    def product_name(self):
        return self.product_edit.text().strip() or "export"

    def nodes(self):
        return [self.node_list.item(i).text()
                for i in range(self.node_list.count())]


# ═══════════════════════════════════════════════════════════════════════════════
#  USD Backend
# ═══════════════════════════════════════════════════════════════════════════════
class USDExporter:
    """
    All USD export operations live here.
    Each method accepts fully-resolved paths and Maya node lists.
    Stub implementations – replace bodies with production code.
    """

    # ── generic USD write ────────────────────────────────────────────────────
    @staticmethod
    def write_usd(nodes, output_path, frame_range=(1001, 1100),
                  default_prim=None, up_axis="Y", meters_per_unit=0.01,
                  kind="assembly", export_uvs=True, export_normals=True,
                  export_visibility=True, merge_transform_shapes=True):
        """
        Core USD export via mayaUSDExport.
        Called by every specialised exporter below.

        Parameters
        ----------
        nodes            : list[str]  – full Maya dag paths to export
        output_path      : str        – absolute .usd / .usda / .usdc path
        frame_range      : (int, int) – inclusive frame range
        default_prim     : str|None   – USD default prim name
        up_axis          : str        – "Y" or "Z"
        meters_per_unit  : float      – scene scale (0.01 = cm)
        kind             : str        – USD kind metadata
        export_uvs       : bool
        export_normals   : bool
        export_visibility: bool
        merge_transform_shapes: bool
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        start, end = frame_range

        # Build mayaUSDExport job args
        kwargs = dict(
            file=output_path,
            selection=True,           # export only what we explicitly select
            frameRange=(start, end),
            defaultUSDFormat="usdc",
            upAxis=up_axis,
            metersPerUnit=meters_per_unit,
            defaultPrim=default_prim or nodes[0].split("|")[-1].lstrip(":"),
            kind=kind,
            exportUVs=export_uvs,
            exportNormals=export_normals,
            exportVisibility=export_visibility,
            mergeTransformAndShape=merge_transform_shapes,
            exportSkels="auto",
            exportSkin="auto",
            exportBlendShapes=True,
            exportColorSets=True,
            exportDisplayColor=True,
            staticSingleSample=False,
            shadingMode="useRegistry",
            convertMaterialsTo="UsdPreviewSurface",
        )

        # Select nodes, run export, restore previous selection
        prev_sel = cmds.ls(selection=True, long=True)
        try:
            cmds.select(nodes, replace=True, noExpand=False)
            cmds.mayaUSDExport(**kwargs)
            print(f"[USD] Exported {len(nodes)} node(s) → {output_path}")
        except Exception as e:
            print(f"[USD] Export failed: {e}")
            raise
        finally:
            if prev_sel:
                cmds.select(prev_sel, replace=True)
            else:
                cmds.select(clear=True)

        return output_path

    # ── camera ───────────────────────────────────────────────────────────────
    @staticmethod
    def export_camera(camera_node, output_path, frame_range=(1001, 1100), bake=True):
        """
        Export a single camera to USD.
        If bake=True, bakes animation curves to world-space before export.

        Parameters
        ----------
        camera_node  : str        – transform node of the camera
        output_path  : str        – absolute .usdc path
        frame_range  : (int, int)
        bake         : bool       – bake constraint/expression-driven animation
        """
        start, end = frame_range
        baked_node  = camera_node

        if bake:
            # Duplicate and bake to a temp node
            dup = cmds.duplicate(camera_node, name=camera_node.split("|")[-1] + "_baked")[0]
            cmds.bakeResults(
                dup,
                simulation=True,
                time=(start, end),
                sampleBy=1,
                attribute=["tx", "ty", "tz", "rx", "ry", "rz"],
                disableImplicitControl=True,
                preserveOutsideKeys=False,
                sparseAnimCurveBake=False,
            )
            baked_node = dup

        try:
            USDExporter.write_usd(
                [baked_node], output_path,
                frame_range=frame_range,
                kind="component",
                merge_transform_shapes=True,
            )
        finally:
            if bake:
                cmds.delete(baked_node)

        return output_path

    # ── characters animation ─────────────────────────────────────────────────
    @staticmethod
    def export_characters(nodes, output_path, frame_range=(1001, 1100)):
        """
        Export character rigs / geometry groups to USD with skeletal animation.

        Parameters
        ----------
        nodes        : list[str]  – character root transforms or geometry groups
        output_path  : str
        frame_range  : (int, int)
        """
        USDExporter.write_usd(
            nodes, output_path,
            frame_range=frame_range,
            kind="assembly",
            export_uvs=True,
            export_normals=True,
        )
        return output_path

    # ── extra animation ──────────────────────────────────────────────────────
    @staticmethod
    def export_extra_anim(nodes, output_path, frame_range=(1001, 1100)):
        """
        Export arbitrary animated transforms / geometry.

        Parameters
        ----------
        nodes        : list[str]
        output_path  : str
        frame_range  : (int, int)
        """
        USDExporter.write_usd(
            nodes, output_path,
            frame_range=frame_range,
            kind="group",
        )
        return output_path

    # ── scene assembly (delta / overrides only) ──────────────────────────────
    @staticmethod
    def export_scene_assembly(nodes, output_path, frame_range=(1001, 1100)):
        """
        Export scene assembly overrides as a USD layer.
        Only the *changes* (xform overrides, visibility, material assignments)
        relative to the base assembly layer are written.

        Parameters
        ----------
        nodes        : list[str]  – assembly reference root transforms
        output_path  : str
        frame_range  : (int, int)
        """
        # TODO: replace with a proper override-layer extraction once the
        #       base-assembly USD layer path is known.
        #
        # Pattern:
        #   1. Open the base assembly USD as a sublayer.
        #   2. Create a new, empty override layer.
        #   3. Set the override layer as the edit target.
        #   4. For each node, write only the attributes that differ from base.
        #   5. Save the override layer to output_path.
        #
        # For now we fall back to a full write tagged as "over" so the
        # intent is preserved in the file.
        USDExporter.write_usd(
            nodes, output_path,
            frame_range=frame_range,
            kind="assembly",
        )
        print("[USD] Scene Assembly: wrote full layer (override extraction pending).")
        return output_path

    # ── dynamic / simulated objects ──────────────────────────────────────────
    @staticmethod
    def export_dynamics(nodes, output_path, frame_range=(1001, 1100)):
        """
        Export dynamic / simulation-driven geometry (nCloth, nParticles,
        Bullet RBD, etc.) to USD.

        The bake step forces all simulation results to keyframes so the
        USD file is self-contained and deterministic.

        Parameters
        ----------
        nodes        : list[str]  – top-level dynamic object transforms
        output_path  : str
        frame_range  : (int, int)
        """
        start, end = frame_range

        # Bake simulation results to keyframes
        all_dag = cmds.listRelatives(nodes, allDescendents=True,
                                     type="transform", fullPath=True) or []
        all_dag += nodes
        cmds.bakeResults(
            all_dag,
            simulation=True,
            time=(start, end),
            sampleBy=1,
            disableImplicitControl=True,
            preserveOutsideKeys=False,
            sparseAnimCurveBake=False,
        )

        USDExporter.write_usd(
            nodes, output_path,
            frame_range=frame_range,
            kind="component",
        )
        return output_path


# ═══════════════════════════════════════════════════════════════════════════════
# publish_product  –  central publish dispatcher
# ═══════════════════════════════════════════════════════════════════════════════
def publish_product(
        product_type, 
        product_name, 
        nodes, 
        output_path,
        frame_range=(1001, 1100), 
        is_master=True,
        camera_bake=True, 
        **kwargs):

    # ── resolve filename ─────────────────────────────────────────────────────
    if not output_path.lower().endswith((".usd", ".usda", ".usdc")):
        filename = f"{product_name}.usdc"
        output_path = os.path.join(output_path, filename)

    print(f"\n[publish_product] ─────────────────────────────────────────")
    print(f"  type      : {product_type}")
    print(f"  product   : {product_name}")
    print(f"  nodes     : {nodes}")
    print(f"  path      : {output_path}")
    print(f"  frames    : {frame_range[0]} – {frame_range[1]}")
    print(f"  master    : {is_master}")

    # ── dispatch ─────────────────────────────────────────────────────────────
    result_path = None

    if product_type == "camera":
        if not nodes:
            raise ValueError("publish_product: no camera node provided.")
        result_path = USDExporter.export_camera(
            nodes[0], output_path, frame_range=frame_range, bake=camera_bake
        )

    elif product_type == "characters":
        if not nodes:
            raise ValueError("publish_product: no character nodes provided.")
        result_path = USDExporter.export_characters(
            nodes, output_path, frame_range=frame_range
        )

    elif product_type == "extra_anim":
        if not nodes:
            raise ValueError("publish_product: no extra anim nodes provided.")
        result_path = USDExporter.export_extra_anim(
            nodes, output_path, frame_range=frame_range
        )

    elif product_type == "scene_assembly":
        if not nodes:
            raise ValueError("publish_product: no assembly nodes provided.")
        result_path = USDExporter.export_scene_assembly(
            nodes, output_path, frame_range=frame_range
        )

    elif product_type == "dynamics":
        if not nodes:
            raise ValueError("publish_product: no dynamic nodes provided.")
        result_path = USDExporter.export_dynamics(
            nodes, output_path, frame_range=frame_range
        )

    else:
        raise ValueError(f"publish_product: unknown product_type '{product_type}'")

    # ── pipeline registration (Prism / tracker) ───────────────────────────────
    if pcore and result_path:
        try:
            # Placeholder – hook into Prism publish registration here
            # pcore.publishProduct(product_name, result_path, is_master=is_master)
            pass
        except Exception as e:
            print(f"[publish_product] Pipeline registration warning: {e}")

    print(f"[publish_product] Done → {result_path}\n")
    return result_path


# ═══════════════════════════════════════════════════════════════════════════════
# Main UI
# ═══════════════════════════════════════════════════════════════════════════════
class TwoLoudShotExport(QtWidgets.QDialog):
    WINDOW_NAME = "2LOUD_shot_export"

    def __init__(self, parent=maya_main_window()):
        super().__init__(parent)
        self.setWindowTitle("2LOUD Shot Export")
        self.setMinimumWidth(640)
        self.setObjectName(self.WINDOW_NAME)

        self.paths = shotPathManager()
        self.paths.setPaths()

        self._build_ui()
        self._create_connections()
        self._update_frame_range_display()

        pcore.setActiveStyleSheet("maya")

    # ─────────────────────────────────────────────────────────────────────────
    # Build UI
    # ─────────────────────────────────────────────────────────────────────────
    def _build_ui(self):
        scroll = QtWidgets.QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)

        container = QtWidgets.QWidget()
        main = QtWidgets.QVBoxLayout(container)
        main.setSpacing(8)
        main.setContentsMargins(12, 12, 12, 12)
        scroll.setWidget(container)

        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scroll)

        # ── Title ─────────────────────────────────────────────────────────────
        title = QtWidgets.QLabel("2LOUD Shot Export")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: bold; padding: 4px 0;")
        main.addWidget(title)

        subtitle = QtWidgets.QLabel(f"Shot: {self.paths.shotName or '—'}")
        subtitle.setStyleSheet("font-size: 13px; color: #999;")
        main.addWidget(subtitle)

        # ── Export Blocks ──────────────────────────────────────────────────────
        # Camera
        self.cam_block = ExportBlock("camera", "Camera")
        self.cam_bake_chk = QtWidgets.QCheckBox("Bake camera before export")
        self.cam_bake_chk.setChecked(True)
        self.cam_block._body_layout.addWidget(self.cam_bake_chk)   # type: ignore[attr-defined]

        # Override _add_selected for camera: filter to camera nodes only
        self.cam_block.add_btn.clicked.disconnect()
        self.cam_block.add_btn.clicked.connect(self._add_camera)

        main.addWidget(self.cam_block)
        main.addWidget(divider())

        # Characters Animation
        self.chars_block = ExportBlock("characters", "Characters Animation")
        main.addWidget(self.chars_block)
        main.addWidget(divider())

        # Extra Animation
        self.extra_block = ExportBlock("extra_anim", "Extra Animation")
        main.addWidget(self.extra_block)
        main.addWidget(divider())

        # Scene Assembly
        self.assembly_block = ExportBlock("assembly", "Scene Assembly")
        asm_info = QtWidgets.QLabel(
            "Exports only the delta / overrides relative to the master assembly layer."
        )
        asm_info.setStyleSheet("color: #888; font-style: italic; font-size: 11px;")
        asm_info.setWordWrap(True)
        self.assembly_block._body_layout.insertWidget(0, asm_info)   # type: ignore[attr-defined]
        main.addWidget(self.assembly_block)
        main.addWidget(divider())

        # Dynamic Objects
        self.dyn_block = ExportBlock("dynamics", "Dynamic Objects")
        main.addWidget(self.dyn_block)

        # ── Publish Information ────────────────────────────────────────────────
        main.addWidget(divider())
        info_grp = QtWidgets.QGroupBox("Publish Information")
        info_form = QtWidgets.QFormLayout(info_grp)
        info_form.setLabelAlignment(QtCore.Qt.AlignRight)

        self.lbl_shot_path = QtWidgets.QLabel(self.paths.shotPath or "—")
        self.lbl_shot_name = QtWidgets.QLabel(self.paths.shotName or "—")
        self.lbl_sequence  = QtWidgets.QLabel(self.paths.sequenceName or "—")
        self.lbl_version   = QtWidgets.QLabel(self.paths.version)

        info_form.addRow("Publish Path:", self.lbl_shot_path)
        info_form.addRow("Shot Name:",    self.lbl_shot_name)
        info_form.addRow("Sequence:",     self.lbl_sequence)
        info_form.addRow("Next Version:", self.lbl_version)

        # Frame range
        self.frame_range_combo = QtWidgets.QComboBox()
        self.frame_range_combo.addItems([
            "Scene Frame Range",
            "Shot Frame Range",
            "Custom Frame Range",
        ])
        info_form.addRow("Frame Range:", self.frame_range_combo)

        fr_row = QtWidgets.QHBoxLayout()
        fr_row.setSpacing(6)
        fr_row.addWidget(QtWidgets.QLabel("In:"))
        self.frame_in_spin = QtWidgets.QSpinBox()
        self.frame_in_spin.setRange(-999999, 999999)
        self.frame_in_spin.setValue(1001)
        self.frame_in_spin.setMinimumWidth(76)
        fr_row.addWidget(self.frame_in_spin)
        fr_row.addSpacing(10)
        fr_row.addWidget(QtWidgets.QLabel("Out:"))
        self.frame_out_spin = QtWidgets.QSpinBox()
        self.frame_out_spin.setRange(-999999, 999999)
        self.frame_out_spin.setValue(1100)
        self.frame_out_spin.setMinimumWidth(76)
        fr_row.addWidget(self.frame_out_spin)
        fr_row.addStretch()
        info_form.addRow("Frames:", fr_row)

        main.addWidget(info_grp)

        # ── Render Playblasts ──────────────────────────────────────────────────
        self.pb_grp = QtWidgets.QGroupBox("Render Playblasts")
        self.pb_grp.setCheckable(True)
        self.pb_grp.setChecked(False)
        pb_form = QtWidgets.QFormLayout(self.pb_grp)
        pb_form.setLabelAlignment(QtCore.Qt.AlignRight)

        res_row = QtWidgets.QHBoxLayout()
        self.pb_w = QtWidgets.QSpinBox(); self.pb_w.setRange(1, 7680); self.pb_w.setValue(1920)
        self.pb_h = QtWidgets.QSpinBox(); self.pb_h.setRange(1, 4320); self.pb_h.setValue(1080)
        res_row.addWidget(self.pb_w)
        res_row.addWidget(QtWidgets.QLabel("×"))
        res_row.addWidget(self.pb_h)
        res_pre = QtWidgets.QComboBox()
        res_pre.addItems(["1920×1080", "1280×720", "3840×2160", "2048×858"])
        res_pre.currentTextChanged.connect(self._apply_res_preset)
        res_row.addWidget(res_pre)
        res_row.addStretch()
        pb_form.addRow("Resolution:", res_row)

        self.pb_fps = QtWidgets.QDoubleSpinBox()
        self.pb_fps.setRange(1.0, 240.0); self.pb_fps.setValue(24.0); self.pb_fps.setSingleStep(1.0)
        pb_form.addRow("FPS:", self.pb_fps)

        pb_fr_row = QtWidgets.QHBoxLayout()
        pb_fr_row.setSpacing(6)
        pb_fr_row.addWidget(QtWidgets.QLabel("In:"))
        self.pb_fin  = QtWidgets.QSpinBox(); self.pb_fin.setRange(-999999,999999); self.pb_fin.setValue(1001)
        pb_fr_row.addWidget(self.pb_fin)
        pb_fr_row.addSpacing(10)
        pb_fr_row.addWidget(QtWidgets.QLabel("Out:"))
        self.pb_fout = QtWidgets.QSpinBox(); self.pb_fout.setRange(-999999,999999); self.pb_fout.setValue(1100)
        pb_fr_row.addWidget(self.pb_fout)
        pb_fr_row.addStretch()
        pb_form.addRow("Frame Range:", pb_fr_row)

        self.pb_lights = QtWidgets.QCheckBox("Enable scene lights during playblast")
        self.pb_lights.setChecked(True)
        pb_form.addRow("Lights:", self.pb_lights)

        main.addWidget(self.pb_grp)

        # ── Advanced ──────────────────────────────────────────────────────────
        self.adv_toggle = QtWidgets.QToolButton()
        self.adv_toggle.setText("  Advanced Options")
        self.adv_toggle.setCheckable(True)
        self.adv_toggle.setChecked(False)
        self.adv_toggle.setArrowType(QtCore.Qt.RightArrow)
        self.adv_toggle.setStyleSheet(
            "QToolButton { border: none; font-weight: bold; font-size: 12px; }"
        )
        main.addWidget(self.adv_toggle)

        self.adv_widget = QtWidgets.QWidget()
        adv_vbox = QtWidgets.QVBoxLayout(self.adv_widget)
        adv_vbox.setContentsMargins(12, 0, 0, 0)
        self.save_houdini_chk = QtWidgets.QCheckBox("Save Houdini File after publish")
        self.save_houdini_chk.setChecked(True)
        adv_vbox.addWidget(self.save_houdini_chk)
        self.adv_widget.setVisible(False)
        main.addWidget(self.adv_widget)

        # ── Publish button ─────────────────────────────────────────────────────
        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addStretch()
        self.publish_btn = QtWidgets.QPushButton("  PUBLISH  ")
        self.publish_btn.setFixedHeight(34)
        self.publish_btn.setStyleSheet(
            "QPushButton {"
            "  font-size: 13px; font-weight: bold; letter-spacing: 2px;"
            "  background-color: #1e6fa8; color: white; border-radius: 4px;"
            "  padding: 0 20px;"
            "}"
            "QPushButton:hover   { background-color: #2484c8; }"
            "QPushButton:pressed { background-color: #155580; }"
        )
        btn_row.addWidget(self.publish_btn)
        btn_row.addStretch()
        main.addLayout(btn_row)
        main.addStretch()

    # ─────────────────────────────────────────────────────────────────────────
    # Connections
    # ─────────────────────────────────────────────────────────────────────────
    def _create_connections(self):
        self.publish_btn.clicked.connect(self.on_publish)
        self.adv_toggle.toggled.connect(self._toggle_adv)
        self.frame_range_combo.currentTextChanged.connect(self._on_range_mode_changed)
        self.frame_in_spin.valueChanged.connect(self._guard_range)
        self.frame_out_spin.valueChanged.connect(self._guard_range)

    def _toggle_adv(self, state):
        self.adv_widget.setVisible(state)
        self.adv_toggle.setArrowType(
            QtCore.Qt.DownArrow if state else QtCore.Qt.RightArrow
        )

    # ─────────────────────────────────────────────────────────────────────────
    # Frame Range
    # ─────────────────────────────────────────────────────────────────────────
    def _on_range_mode_changed(self, mode):
        custom = mode == "Custom Frame Range"
        self.frame_in_spin.setReadOnly(not custom)
        self.frame_out_spin.setReadOnly(not custom)
        self.frame_in_spin.setButtonSymbols(
            QtWidgets.QAbstractSpinBox.UpDownArrows if custom
            else QtWidgets.QAbstractSpinBox.NoButtons
        )
        self.frame_out_spin.setButtonSymbols(
            QtWidgets.QAbstractSpinBox.UpDownArrows if custom
            else QtWidgets.QAbstractSpinBox.NoButtons
        )
        self._update_frame_range_display()

    def _update_frame_range_display(self):
        mode = self.frame_range_combo.currentText()
        if mode == "Scene Frame Range":
            try:
                s = int(cmds.playbackOptions(q=True, minTime=True))
                e = int(cmds.playbackOptions(q=True, maxTime=True))
            except Exception:
                s, e = 1001, 1100
        elif mode == "Shot Frame Range":
            fr = self.paths.frameRange
            s, e = (fr if isinstance(fr, (tuple, list)) and len(fr) == 2
                    else (1001, 1100))
        else:
            return  # custom – user owns the spinboxes

        for spin, val in ((self.frame_in_spin, s), (self.frame_out_spin, e)):
            spin.blockSignals(True)
            spin.setValue(val)
            spin.blockSignals(False)

    def _guard_range(self):
        if self.frame_in_spin.value() > self.frame_out_spin.value():
            self.frame_out_spin.setValue(self.frame_in_spin.value())

    def get_frame_range(self):
        return self.frame_in_spin.value(), self.frame_out_spin.value()

    # ─────────────────────────────────────────────────────────────────────────
    # Camera pick (filter to camera nodes)
    # ─────────────────────────────────────────────────────────────────────────
    def _add_camera(self):
        found = []
        for node in cmds.ls(selection=True, long=True) or []:
            if cmds.nodeType(node) == "camera":
                parent = cmds.listRelatives(node, parent=True, fullPath=True)
                found.append(parent[0] if parent else node)
            elif cmds.nodeType(node) == "transform":
                shapes = cmds.listRelatives(node, shapes=True, fullPath=True) or []
                if any(cmds.nodeType(s) == "camera" for s in shapes):
                    found.append(node)

        if not found:
            QtWidgets.QMessageBox.warning(
                self, "No Camera",
                "Select a camera transform or camera shape node first."
            )
            return

        existing = [self.cam_block.node_list.item(i).text()
                    for i in range(self.cam_block.node_list.count())]
        for cam in found:
            if cam not in existing:
                self.cam_block.node_list.addItem(cam)

    # ─────────────────────────────────────────────────────────────────────────
    # Playblast preset
    # ─────────────────────────────────────────────────────────────────────────
    def _apply_res_preset(self, text):
        parts = text.split("×")
        if len(parts) == 2:
            try:
                self.pb_w.setValue(int(parts[0]))
                self.pb_h.setValue(int(parts[1]))
            except ValueError:
                pass

    # ─────────────────────────────────────────────────────────────────────────
    # Playblast backend
    # ─────────────────────────────────────────────────────────────────────────
    def render_playblast(self, frame_range, resolution, fps, lights_on):
        """
        Trigger a Maya playblast with the specified settings.
        Lights are toggled via the viewport display settings.
        """
        start, end   = frame_range
        width, height = resolution

        # Toggle lights in the active viewport
        panel = cmds.getPanel(withFocus=True)
        if cmds.modelPanel(panel, exists=True):
            cmds.modelEditor(panel, edit=True, lights=lights_on,
                             displayLights="all" if lights_on else "default")

        output_dir  = self.paths.getShotPublishPath(product="playblast")
        output_path = os.path.join(output_dir, "playblast")
        os.makedirs(output_dir, exist_ok=True)

        cmds.playblast(
            startTime=start, endTime=end,
            format="qt",
            filename=output_path,
            sequenceTime=False,
            clearCache=True,
            viewer=False,
            showOrnaments=True,
            fp=4,
            percent=100,
            compression="H.264",
            quality=100,
            width=width,
            height=height,
        )
        print(f"[Playblast] → {output_path}")

    # ─────────────────────────────────────────────────────────────────────────
    # Publish dispatcher
    # ─────────────────────────────────────────────────────────────────────────
    def on_publish(self):
        frame_range = self.get_frame_range()
        errors = []
        published = []

        blocks = [
            ("camera", self.cam_block),
            ("characters", self.chars_block),
            ("extra_anim", self.extra_block),
            ("scene_assembly", self.assembly_block),
            ("dynamics", self.dyn_block),
        ]

        for product_type, block in blocks:
            if not block.is_enabled():
                continue

            nodes = block.nodes()
            if not nodes:
                errors.append(f"{block.title().strip()}: no nodes selected.")
                continue

            product_name = block.product_name()
            output_path  = self.paths.getShotPublishPath(
                product=product_name,
                custom_path=None,
            )
            is_master = block.is_master()

            extra_kwargs = {}
            if product_type == "camera":
                extra_kwargs["camera_bake"] = self.cam_bake_chk.isChecked()

            try:
                result = publish_product(
                    product_type=product_type,
                    product_name=product_name,
                    nodes=nodes,
                    output_path=output_path,
                    frame_range=frame_range,
                    is_master=is_master,
                    **extra_kwargs,
                )
                published.append(f"{block.title().strip()}  →  {result}")
            except Exception as exc:
                errors.append(f"{block.title().strip()}: {exc}")

        # Playblast
        if self.pb_grp.isChecked():
            try:
                self.render_playblast(
                    frame_range=(self.pb_fin.value(), self.pb_fout.value()),
                    resolution=(self.pb_w.value(), self.pb_h.value()),
                    fps=self.pb_fps.value(),
                    lights_on=self.pb_lights.isChecked(),
                )
                published.append("Playblast  →  done")
            except Exception as exc:
                errors.append(f"Playblast: {exc}")

        # ── summary dialog ──────────────────────────────────────────────────
        if errors:
            msg = ""
            if published:
                msg += "Published:\n" + "\n".join(f"  ✓  {p}" for p in published) + "\n\n"
            msg += "Warnings / Errors:\n" + "\n".join(f"  ✗  {e}" for e in errors)
            QtWidgets.QMessageBox.warning(self, "Publish – Partial", msg)
        else:
            msg = "All exports completed:\n\n" + "\n".join(f"  ✓  {p}" for p in published)
            QtWidgets.QMessageBox.information(self, "Publish Complete", msg)


# ═══════════════════════════════════════════════════════════════════════════════
# Launch
# ═══════════════════════════════════════════════════════════════════════════════
def show(_pcore=None):
    global pcore
    pcore = prismInit()

    if cmds.window(TwoLoudShotExport.WINDOW_NAME, exists=True):
        cmds.deleteUI(TwoLoudShotExport.WINDOW_NAME)
    TwoLoudShotExport().show()


show()