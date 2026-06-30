# ///////////////////////////////////////////////////////////////////////////////////////
# usdRefView - USD reference and dependency viewer with material browser
# by 2LOUD - Displays USD asset references, sublayers, and material assignments
# ///////////////////////////////////////////////////////////////////////////////////////
# usd_reference_viewer.py

import sys
import os
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QPushButton,
    QFileDialog, QListWidget, QLabel, QTreeWidget, QTreeWidgetItem, QHeaderView, QMenu, QHBoxLayout
)
from PySide6.QtCore import Qt

import subprocess
from Addons.PrismUSDviewer.setScene import getUsdScene

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

sys.path.append(tVars.PRISM_PYSIDE_PATH)

from Addons.PrismUSDviewer.usdt import Usd, Sdf, UsdUtils, UsdShade

def collect_usd_dependencies(stage):
    dependencies = set()

    def collect_sublayers(layer):
        for sublayer_path in layer.subLayerPaths:
            dependencies.add(sublayer_path)
            sub_layer = layer.GetSubLayerPaths()
        
        for sublayer_path in layer.subLayerPaths:
            sub_layer = layer.GetSubLayerPaths()

    def walk_layer(layer):
        for sub_path in layer.subLayerPaths:
            dependencies.add(sub_path)
            sub_layer = Usd.Stage.Open(sub_path)
            if sub_layer:
                walk_layer(sub_layer.GetRootLayer())

    root_layer = stage.GetRootLayer()
    walk_layer(root_layer)

    for prim in stage.Traverse():
        ref_list = prim.GetMetadata("references")
        if ref_list:
            for ref in ref_list.GetAddedOrExplicitItems():
                if ref.assetPath:
                    dependencies.add(ref.assetPath)

        payload_list = prim.GetMetadata("payload")
        if payload_list:
            for payload in payload_list.GetAddedOrExplicitItems():
                if payload.assetPath:
                    dependencies.add(payload.assetPath)

    return dependencies


def collect_usd_materials(stage):
    materials = set()

    if not stage:
        return materials

    for prim in stage.Traverse():
        if not prim.IsValid():
            continue

        material = UsdShade.Material(prim)
        if material:
            materials.add(str(prim.GetPath()))

    return materials

class UsdReferenceViewerOld(QWidget):
    def __init__(self, usd_path):
        super().__init__()
        self.setWindowTitle("USD Reference Viewer")
        #self.setGeometry(200, 200, 300, 300)
        
        self.layout = QVBoxLayout()
        
        self.label = QLabel(f"USD File: {usd_path.split('/')[-1]}")
        self.layout.addWidget(self.label)
        
        self.references_list = QListWidget()
        self.layout.addWidget(self.references_list)
        
        self.setLayout(self.layout)
        self.show_references(usd_path)
    
    def show_references(self, file_path):
        self.references_list.clear()
        
        stage = getUsdScene(file_path)
        
        if not stage:
            self.references_list.addItem("Failed to open USD file.")
            return
        

        refs = collect_usd_dependencies(stage)
        
        if refs:
            for ref_path in sorted(refs):
                self.references_list.addItem(ref_path)
        else:
            self.references_list.addItem("No references found.")


class UsdReferenceViewer2(QWidget):
    def __init__(self, usd_path):
        super().__init__()
        self.setWindowTitle("USD Reference Viewer")
        
        self.layout = QVBoxLayout(self)

        file_name = os.path.basename(usd_path)
        self.label = QLabel(f"<b>USD File:</b> {file_name}")
        self.layout.addWidget(self.label)

        # Tree widget instead of list
        self.references_tree = QTreeWidget()
        self.references_tree.setColumnCount(3)
        self.references_tree.setHeaderLabels(["Name", "Path", "Type"])
        self.references_tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.references_tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.references_tree.customContextMenuRequested.connect(self.open_context_menu)

        self.layout.addWidget(self.references_tree)

        self.show_references(usd_path)

    def show_references(self, file_path):
        self.references_tree.clear()

        stage = getUsdScene(file_path)

        if not stage:
            self.add_message("Failed to open USD file.")
            return

        refs = collect_usd_dependencies(stage)

        if not refs:
            self.add_message("No references found.")
            return

        for ref_path in sorted(refs):
            name = os.path.basename(ref_path)
            ext = os.path.splitext(ref_path)[1].replace(".", "").upper()

            item = QTreeWidgetItem([name, ref_path, ext])
            item.setToolTip(1, ref_path)
            self.references_tree.addTopLevelItem(item)

    def add_message(self, message):
        item = QTreeWidgetItem([message, "", ""])
        self.references_tree.addTopLevelItem(item)

    def open_context_menu(self, position):
        item = self.references_tree.itemAt(position)
        if not item:
            return

        path = item.text(1)
        if not path:
            return

        menu = QMenu()

        open_action = menu.addAction("Open in Explorer")
        copy_action = menu.addAction("Copy Full Path")

        action = menu.exec_(self.references_tree.viewport().mapToGlobal(position))

        if action == open_action:
            self.open_in_explorer(path)
        elif action == copy_action:
            QApplication.clipboard().setText(path)

    def open_in_explorer(self, path):
        if os.path.exists(path):
            # Windows
            subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')


class UsdReferenceViewer(QWidget):
    def __init__(self, usd_path):
        super().__init__()
        self.setWindowTitle("USD Reference Viewer")
        self.resize(900, 550)

        self.usd_path = usd_path
        self.stage = getUsdScene(usd_path)

        self.layout = QVBoxLayout(self)

        # File label
        file_name = os.path.basename(usd_path)
        self.label = QLabel(f"<b>USD File:</b> {file_name}")
        self.layout.addWidget(self.label)

        # === Top Button Panel ===
        button_layout = QHBoxLayout()

        self.references_btn = QPushButton("References")
        self.materials_btn = QPushButton("Materials")

        self.references_btn.clicked.connect(self.show_references)
        self.materials_btn.clicked.connect(self.show_materials)

        button_layout.addWidget(self.references_btn)
        button_layout.addWidget(self.materials_btn)
        button_layout.addStretch()

        self.layout.addLayout(button_layout)

        # === Tree Widget ===
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["Name", "Path", "Type"])
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.open_context_menu)

        self.layout.addWidget(self.tree)

        # Default view
        self.show_references()

    # ==============================
    # REFERENCES VIEW
    # ==============================
    def show_references(self):
        self.tree.clear()

        if not self.stage:
            self.add_message("Failed to open USD file.")
            return

        refs = collect_usd_dependencies(self.stage)

        if not refs:
            self.add_message("No references found.")
            return

        for ref_path in sorted(refs):
            name = os.path.basename(ref_path)
            ext = os.path.splitext(ref_path)[1].replace(".", "").upper()

            item = QTreeWidgetItem([name, ref_path, ext])
            item.setToolTip(1, ref_path)
            self.tree.addTopLevelItem(item)

    # ==============================
    # MATERIALS VIEW
    # ==============================
    def show_materials(self):
        self.tree.clear()

        if not self.stage:
            self.add_message("Failed to open USD file.")
            return

        materials_found = False

        for prim in self.stage.Traverse():
            material = UsdShade.Material(prim)
            if material:
                materials_found = True
                name = prim.GetName()
                path = str(prim.GetPath())
                type_name = prim.GetTypeName()

                item = QTreeWidgetItem([name, path, type_name])
                item.setToolTip(1, path)
                self.tree.addTopLevelItem(item)

        if not materials_found:
            self.add_message("No materials found.")

    # ==============================
    # HELPERS
    # ==============================
    def add_message(self, message):
        item = QTreeWidgetItem([message, "", ""])
        self.tree.addTopLevelItem(item)

    def open_context_menu(self, position):
        item = self.tree.itemAt(position)
        if not item:
            return

        path = item.text(1)
        if not path:
            return

        menu = QMenu()

        open_action = menu.addAction("Open in Explorer")
        copy_action = menu.addAction("Copy Full Path")

        action = menu.exec_(self.tree.viewport().mapToGlobal(position))

        if action == open_action:
            self.open_in_explorer(path)
        elif action == copy_action:
            QApplication.clipboard().setText(path)

    def open_in_explorer(self, path):
        if os.path.exists(path):
            subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')




if __name__ == "__main__":
    app = QApplication(sys.argv)
    script_dir = Path(__file__).resolve().parent
    geom_path = script_dir.parent.parent / "data" / "sensitive" / "placeholder" / "geometry.usdc"
    viewer = UsdReferenceViewer(str(geom_path))
    viewer.show()
    sys.exit(app.exec())