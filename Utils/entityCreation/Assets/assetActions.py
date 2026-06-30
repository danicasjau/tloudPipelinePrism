# ///////////////////////////////////////////////////////////////////////////////////////
# assetActions - Asset action handlers for Prism project browser context menu
# by 2LOUD - Handles asset creation, deletion, and USD viewer integration
# ///////////////////////////////////////////////////////////////////////////////////////

from astCreation import usdAsset_dialog as astd
import os
import json
import shutil

from PySide6.QtCore import *   
from PySide6.QtGui import *
from PySide6.QtWidgets import *

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

ASSET_INFO_PATH = tVars.assetInfoPath 

class allAstActions():
    def __init__(self, core, usdViewer=None):
        self.core = core
        self.usdViewer = usdViewer


    def openCreateAssetDlg(self, parent, path):
        dlg = astd.CreateAssetCustomDlg(self.core, parent=parent, path=path)
        dlg.show()

    def deleteAssetJsonPath(self, assetPath):
        print("Delate Asset Json Path")
        asset_name = os.path.basename(os.path.normpath(assetPath))

        # Read JSON file
        with open(ASSET_INFO_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        assets = data.get("assets", {})

        if asset_name not in assets:
            return False

        del assets[asset_name]

        with open(ASSET_INFO_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True

    def deleteAsset(self, assetPath):
        while True:
            try:
                if os.path.exists(assetPath):
                    shutil.rmtree(assetPath)
                    if not self.deleteAssetJsonPath(assetPath):
                        print("Unable to remove from json path")
                if self.core.useLocalFiles:
                    lShotPath = assetPath.replace(
                        self.core.projectPath, self.core.localProjectPath
                    )
                    if os.path.exists(lShotPath):
                        shutil.rmtree(lShotPath)
                        self.deleteAssetJsonPath(assetPath)
                break
            except Exception as e:
                msg = (
                    'Permission denied.\nAnother programm uses files in the shotfolder.\n\nThe shot "%s" could not be deleted completly.\n\n%s'
                    % (assetPath, str(e)),
                )
                result = self.core.popupQuestion(msg, buttons=["Retry", "Cancel"])
                if result == "Cancel":
                    self.core.popup("Deleting shot canceled.")
                    break

    def confirmDelete(self, path):
        title = "⚠️⚠️  ASSET DELATION - EXTREME WARNING  ⚠️⚠️"
        msg = (
            f"YOU ARE ABOUT TO DELETE THE {os.path.basename(path)} ASSET.\n\n This action is **IRREVERSIBLE** and **DANGEROUS**. There is NO undo.\n"
            "The asset will be COMPLETELY REMOVED from the project. ALL references will BREAK. ALL dependent paths will FAIL. "
            "This MAY corrupt scenes, tools, or pipelines. \n Proceed ONLY if you know what you are doing. If you are unsure — CANCEL. \n\n"
            f"DELETION ASSET: {os.path.basename(path)} \n Do you REALLY want to continue?"
        )
        result = self.core.popupQuestion(msg, title=title, icon=QMessageBox.Critical)
        if result == "Yes":
            result2 = self.core.popupQuestion("THE ASSET WILL BE REMOVED. Confirm: Action ireversible")
            if result2 == "Yes":
                self.deleteAsset(path)
                self.core.pb.refreshUI()
                print("Entity deleted")
            else:
                return
        else:
            return

    def assetActionPanel(self, origin, menu, index):
        cItem = origin.tw_tree.itemFromIndex(index)
        if cItem is None:
            path = self.core.assetPath
        else:
            path = cItem.data(0, Qt.UserRole)["paths"][0]

        print(f"INFO asset sending path: {path}")
        action = QAction("Create Asset l2", origin)
        action.triggered.connect(lambda: self.openCreateAssetDlg(origin, path))

        btn = QPushButton("Delete Asset")
        btn.setStyleSheet("""QPushButton { background-color: rgba(255, 0, 0, 0.2);}
        QPushButton:hover {background-color: rgba(255, 0, 0, 0.4);}""")
        btn.clicked.connect(lambda: self.confirmDelete(f"{path}"))

        deleteAction = QWidgetAction(origin)
        deleteAction.setDefaultWidget(btn)

        hasId = False
        for act in menu.actions():
            if act.text() == "Omit Asset":
                hasId = True
                break

        btnView = QAction("View Asset USD")
        btnView.triggered.connect(lambda: self.usdViewer.updateUsdViewer(f"{path}"))
        #btnView.setStyleSheet("""QPushButton { background-color: rgba(0, 255, 0, 0.2);}""")

        # setOnViewer = QWidgetAction(origin)
        # setOnViewer.setDefaultWidget(btnView)

        if menu.actions():
            menu.insertAction(menu.actions()[0], btnView)
            menu.insertAction(menu.actions()[0], action)
            if hasId:
                menu.addAction(deleteAction) 
        else:
            menu.addAction(action)
            menu.addAction(btnView)
            if hasId: 
                menu.addAction(deleteAction)

    # USD FUNCTIONS
