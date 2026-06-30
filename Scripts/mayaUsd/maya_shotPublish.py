import os
import sys

from maya import cmds

try:
    from PySide6 import QtWidgets, QtCore
except ImportError:
    from PySide2 import QtWidgets, QtCore
try:
    from shiboken6 import wrapInstance
except ImportError:
    from shiboken2 import wrapInstance

import maya.OpenMayaUI as omui

# ════════════════════════════════════════════════════════════════════════
# Maya Main Window
# ════════════════════════════════════════════════════════════════════════

def maya_main_window():
    ptr = omui.MQtUtil.mainWindow()
    if ptr:
        return wrapInstance(int(ptr), QtWidgets.QWidget)

    return None

# ════════════════════════════════════════════════════════════════════════
# USD Export Backend
# ════════════════════════════════════════════════════════════════════════

class USDExporter:
    @staticmethod
    def export_usd(
            nodes, output_path, frame_range=(1001, 1100), bake=False):

        if not nodes:
            raise RuntimeError("No nodes specified.")

        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        start, end = frame_range
        previous_selection = cmds.ls(selection=True, long=True) or []

        baked_nodes = []

        try:
            export_nodes = nodes

            # ----------------------------------------------------------
            # Bake animation if needed
            # ----------------------------------------------------------
            if bake:
                export_nodes = []
                for node in nodes:
                    baked = cmds.duplicate(node, name=node.split("|")[-1] + "_baked")[0]

                    cmds.bakeResults(
                        baked,
                        simulation=True,
                        time=(start, end),
                        sampleBy=1,
                        disableImplicitControl=True,
                        preserveOutsideKeys=False,
                        sparseAnimCurveBake=False,
                    )

                    baked_nodes.append(baked)
                    export_nodes.append(baked)

            # ----------------------------------------------------------
            # Export
            # ----------------------------------------------------------
            cmds.select(export_nodes, replace=True)

            cmds.mayaUSDExport(
                file=output_path,
                selection=True,
                frameRange=(start, end),
                defaultUSDFormat="usdc",
                shadingMode="useRegistry",
                exportUVs=True,
                exportColorSets=True,
                exportDisplayColor=True,
                exportVisibility=True,
                exportBlendShapes=True,
                mergeTransformAndShape=True,
            )

            print("\n[USD EXPORT SUCCESS]")
            print(f"Nodes : {export_nodes}")
            print(f"File  : {output_path}")

        finally:
            if baked_nodes:
                cmds.delete(baked_nodes)

            if previous_selection:
                cmds.select(previous_selection, replace=True)
            else:
                cmds.select(clear=True)

        return output_path


# ════════════════════════════════════════════════════════════════════════
# Export Block Widget
# ════════════════════════════════════════════════════════════════════════

class ExportBlock(QtWidgets.QGroupBox):
    def __init__(self, title, parent=None):
        super().__init__(title, parent)

        self.setCheckable(True)
        self.setChecked(True)

        layout = QtWidgets.QVBoxLayout(self)

        # --------------------------------------------------------------
        # Node list
        # --------------------------------------------------------------
        self.node_list = QtWidgets.QListWidget()
        self.node_list.setMinimumHeight(90)

        layout.addWidget(self.node_list)

        # --------------------------------------------------------------
        # Buttons
        # --------------------------------------------------------------
        button_row = QtWidgets.QHBoxLayout()

        self.add_btn = QtWidgets.QPushButton("Add Selected")
        self.remove_btn = QtWidgets.QPushButton("Remove")
        self.clear_btn = QtWidgets.QPushButton("Clear")

        button_row.addWidget(self.add_btn)
        button_row.addWidget(self.remove_btn)
        button_row.addWidget(self.clear_btn)

        layout.addLayout(button_row)

        # --------------------------------------------------------------
        # Connections
        # --------------------------------------------------------------
        self.add_btn.clicked.connect(self.add_selected)
        self.remove_btn.clicked.connect(self.remove_selected)
        self.clear_btn.clicked.connect(self.node_list.clear)

    # ------------------------------------------------------------------
    # Add current Maya selection
    # ------------------------------------------------------------------
    def add_selected(self):
        selection = cmds.ls(selection=True, long=True) or []
        existing = [
            self.node_list.item(i).text()
            for i in range(self.node_list.count())
        ]
        for node in selection:
            if node not in existing:
                self.node_list.addItem(node)

    # ------------------------------------------------------------------
    # Remove selected rows
    # ------------------------------------------------------------------
    def remove_selected(self):
        for item in self.node_list.selectedItems():
            self.node_list.takeItem(
                self.node_list.row(item)
            )

    # ------------------------------------------------------------------
    # Get node list
    # ------------------------------------------------------------------
    def nodes(self):
        return [
            self.node_list.item(i).text()
            for i in range(self.node_list.count())
        ]


# ════════════════════════════════════════════════════════════════════════
# Main UI
# ════════════════════════════════════════════════════════════════════════

class TwoLoudShotExport(QtWidgets.QDialog):
    WINDOW_NAME = "TwoLoudShotExport"

    def __init__(self, parent=maya_main_window()):
        super().__init__(parent)
        self.setObjectName(self.WINDOW_NAME)
        self.setWindowTitle("2LOUD Shot Export")
        self.resize(650, 700)
        self.build_ui()

    # ------------------------------------------------------------------
    # Build UI
    # ------------------------------------------------------------------
    def build_ui(self):
        main_layout = QtWidgets.QVBoxLayout(self)
        # ==============================================================
        # TITLE
        # ==============================================================
        title = QtWidgets.QLabel("2LOUD USD Export")
        title.setAlignment(QtCore.Qt.AlignCenter)
        title.setStyleSheet("""
            font-size: 22px;
            font-weight: bold;
            padding: 10px;
        """)

        main_layout.addWidget(title)

        # ==============================================================
        # CAMERA
        # ==============================================================
        self.camera_block = ExportBlock("Camera")
        self.camera_bake_chk = QtWidgets.QCheckBox("Bake Camera Animation")
        self.camera_bake_chk.setChecked(True)
        self.camera_block.layout().addWidget(self.camera_bake_chk)

        main_layout.addWidget(self.camera_block)

        # ==============================================================
        # CHARACTERS
        # ==============================================================
        self.characters_block = ExportBlock("Characters")
        main_layout.addWidget(self.characters_block)

        # ==============================================================
        # DYNAMICS
        # ==============================================================
        self.dynamics_block = ExportBlock("Dynamics")
        main_layout.addWidget(self.dynamics_block)

        # ==============================================================
        # FRAME RANGE
        # ==============================================================
        frame_group = QtWidgets.QGroupBox("Frame Range")
        frame_layout = QtWidgets.QHBoxLayout(frame_group)

        self.start_frame = QtWidgets.QSpinBox()
        self.end_frame = QtWidgets.QSpinBox()

        self.start_frame.setRange(-100000, 100000)
        self.end_frame.setRange(-100000, 100000)

        self.start_frame.setValue(
            int(cmds.playbackOptions(q=True, minTime=True))
        )

        self.end_frame.setValue(
            int(cmds.playbackOptions(q=True, maxTime=True))
        )

        frame_layout.addWidget(QtWidgets.QLabel("Start"))
        frame_layout.addWidget(self.start_frame)

        frame_layout.addSpacing(20)

        frame_layout.addWidget(QtWidgets.QLabel("End"))
        frame_layout.addWidget(self.end_frame)

        main_layout.addWidget(frame_group)

        # ==============================================================
        # OUTPUT PATH
        # ==============================================================
        output_group = QtWidgets.QGroupBox("Output Folder")
        output_layout = QtWidgets.QHBoxLayout(output_group)
        self.output_path = QtWidgets.QLineEdit(
            r"C:\temp"
        )

        self.browse_btn = QtWidgets.QPushButton("Browse")

        output_layout.addWidget(self.output_path)
        output_layout.addWidget(self.browse_btn)

        main_layout.addWidget(output_group)

        # ==============================================================
        # PUBLISH BUTTON
        # ==============================================================
        self.export_btn = QtWidgets.QPushButton("EXPORT USD")

        self.export_btn.setMinimumHeight(42)

        self.export_btn.setStyleSheet("""
            QPushButton {
                background-color: #2274A5;
                color: white;
                font-size: 12px;
                border-radius: 2px;
            }

            QPushButton:hover {
                background-color: #2D8BC7;
            }
        """)

        main_layout.addWidget(self.export_btn)

        # ==============================================================
        # Connections
        # ==============================================================
        self.export_btn.clicked.connect(
            self.export_all
        )

        self.browse_btn.clicked.connect(
            self.browse_output
        )

    # ------------------------------------------------------------------
    # Browse output folder
    # ------------------------------------------------------------------
    def browse_output(self):
        path = QtWidgets.QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if path:
            self.output_path.setText(path)

    # ------------------------------------------------------------------
    # Export all enabled blocks
    # ------------------------------------------------------------------
    def export_all(self):
        output_dir = self.output_path.text()
        frame_range = (self.start_frame.value(), self.end_frame.value())

        exports = []

        # ==============================================================
        # CAMERA
        # ==============================================================
        if self.camera_block.isChecked():
            nodes = self.camera_block.nodes()
            if nodes:
                path = os.path.join(
                    output_dir,
                    "camera.usdc"
                )

                USDExporter.export_usd(
                    nodes=[nodes[0]],
                    output_path=path,
                    frame_range=frame_range,
                    bake=self.camera_bake_chk.isChecked(),
                )

                exports.append(path)

        # ==============================================================
        # CHARACTERS
        # ==============================================================
        if self.characters_block.isChecked():
            nodes = self.characters_block.nodes()
            if nodes:
                path = os.path.join(
                    output_dir,
                    "characters.usdc"
                )

                USDExporter.export_usd(
                    nodes=nodes,
                    output_path=path,
                    frame_range=frame_range,
                    bake=False,
                )

                exports.append(path)

        # ==============================================================
        # DYNAMICS
        # ==============================================================
        if self.dynamics_block.isChecked():
            nodes = self.dynamics_block.nodes()
            if nodes:
                path = os.path.join(
                    output_dir,
                    "dynamics.usdc"
                )

                USDExporter.export_usd(
                    nodes=nodes,
                    output_path=path,
                    frame_range=frame_range,
                    bake=True,
                )

                exports.append(path)

        # ==============================================================
        # Summary
        # ==============================================================
        if exports:
            QtWidgets.QMessageBox.information(
                self,
                "Export Complete",
                "USD Export Finished:\n\n" +
                "\n".join(exports)
            )

        else:
            QtWidgets.QMessageBox.warning(
                self,
                "Nothing Exported",
                "No valid export nodes found."
            )


# ════════════════════════════════════════════════════════════════════════
# Launch
# ════════════════════════════════════════════════════════════════════════

def show():
    if cmds.window(TwoLoudShotExport.WINDOW_NAME, exists=True):
        cmds.deleteUI(TwoLoudShotExport.WINDOW_NAME)

    win = TwoLoudShotExport()
    win.show()
    return win

show()