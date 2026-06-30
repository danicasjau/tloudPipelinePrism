try:
    from PySide6.QtCore import *   
    from PySide6.QtGui import *
    from PySide6.QtWidgets import *
    from PySide6.QtCore import QThread, Signal
except:
    from qtpy.QtCore import *    # pyright: ignore[reportMissingImports]
    from qtpy.QtGui import * # pyright: ignore[reportMissingImports]
    from qtpy.QtWidgets import * # pyright: ignore[reportMissingImports]
    from qtpy.QtCore import QThread, Signal # pyright: ignore[reportMissingImports]

from shiboken6 import isValid
import inspect
import os


class beatifulPrism():
    def __init__(self, core):
        self.active = False
        if core:
            self.core = core

    def _beatifulPrism(self, core=None):
        if core:
            self.core = core

        # Create timer once
        if not hasattr(self, "_beautiful_timer"):
            parent = self.core.pb.sceneBrowser
            self._beautiful_timer = QTimer(parent)
            self._beautiful_timer.setObjectName("beautiful_timer")
            self._beautiful_timer.timeout.connect(self.setProductFastViewDots)
            self._beautiful_timer.setInterval(120)

        if self._beautiful_timer.isActive():
                self._beautiful_timer.stop()
                self.core.pb.refreshUI()
        else:
            self._beautiful_timer.start()

        
    def check_master_files(self, root_path):
        valid_extensions = {".usd", ".usda", ".usdc", ".fbx"}
        results = []

        if not os.path.isdir(root_path):
            return results
        for entry in os.listdir(root_path):
            subfolder_path = os.path.join(root_path, entry)
            if not os.path.isdir(subfolder_path):
                continue  # skip files
            has_valid_file = False
            if os.path.isdir(os.path.join(subfolder_path, "master")):
                master_path = os.path.join(subfolder_path, "master")
                for file in os.listdir(master_path):
                    _, ext = os.path.splitext(file)
                    if ext.lower() in valid_extensions:
                        has_valid_file = True
                        break

            results.append(has_valid_file)
        return results

    def find_asset_by_name(self, name, case_sensitive=True):
        assets = self.core.entities.getAssets()
        if not case_sensitive:
            name = name.lower()

        for asset in assets:
            path = asset.get("asset_path", "")
            asset_name = path.split("\\")[-1]

            if not case_sensitive:
                asset_name = asset_name.lower()

            if asset_name == name:
                return asset

        return None

    def setProductFastViewDots(self):
        for item in (self.core.pb.productBrowser.w_entities.pages[0].itemWidgets + self.core.pb.sceneBrowser.w_entities.pages[0].itemWidgets): #sceneBrowser
            if item and isValid(item) and item.isVisible():
                existing_dots = item.findChildren(QLabel, "entity_dot")
                if existing_dots:
                    continue

                for child in item.children():
                    if isinstance(child, QLabel) and isValid(child):
                        assetName = child.text()
                        if assetName != "" and assetName != None:
                            break
                
                assetEntity = self.find_asset_by_name(assetName)
                path = assetEntity["asset_path"]
                productsFiles = self.check_master_files(str(os.path.join(self.core.projectPath, "03_Production", "Assets", path, "Export")))
                item.setStyleSheet("""background-color: transparent;""")
                dot_size = 6
                spacing = 3
                for i in range(len(productsFiles)):
                    if productsFiles[i] == True:
                        color = "#04f700"
                    else:
                        color = "#ff0800"
                    dot = QLabel(item)
                    dot.setObjectName("entity_dot") 
                    dot.setFixedSize(dot_size, dot_size)
                    dot.move(item.width() - dot_size - 5, 5 + i * (dot_size + spacing)) # item.width() 
                    dot.setStyleSheet(f"""
                        background-color: {color};
                        border-radius: {dot_size // 2}px;
                    """)
                    dot.show()
            else:
                pass