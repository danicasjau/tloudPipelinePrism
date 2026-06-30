# ///////////////////////////////////////////////////////////////////////////////////////
# shotActions - Shot action handlers for Prism project browser context menu
# by 2LOUD - Handles shot creation, deletion, and USD viewer integration
# ///////////////////////////////////////////////////////////////////////////////////////

from Utils.entityCreation.Shots import usdShot_dialog as shtd
import os
import json
import shutil

from PySide6.QtCore import *   
from PySide6.QtGui import *
from PySide6.QtWidgets import *

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()


SHOT_INFO_PATH = tVars.shotInfoPath

class allShotActions():
    def __init__(self, core, usdViewer=None):
        self.core = core
        self.usdViewer = usdViewer

    def openCreateShotDlg(self, parent, path):
        dlg = shtd.CreateShotCustomDlg(self.core, parent=parent)
        dlg.show()

    def deleteShotJsonPath(self, shotPath):
        print("Delete Shot Json Path")
        shot_name = os.path.basename(os.path.normpath(shotPath))

        # Read JSON file
        with open(SHOT_INFO_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)

        shots = data.get("shots", {})

        if shot_name not in shots:
            return False

        del shots[shot_name]

        with open(SHOT_INFO_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)
        return True

    def deleteShot(self, shotPath):
        while True:
            try:
                if os.path.exists(shotPath):
                    shutil.rmtree(shotPath)
                    if not self.deleteShotJsonPath(shotPath):
                        print("Unable to remove from json path")
                if self.core.useLocalFiles:
                    lShotPath = shotPath.replace(
                        self.core.projectPath, self.core.localProjectPath
                    )
                    if os.path.exists(lShotPath):
                        shutil.rmtree(lShotPath)
                        self.deleteShotJsonPath(shotPath)
                break
            except Exception as e:
                msg = (
                    'Permission denied.\nAnother programm uses files in the shotfolder.\n\nThe shot "%s" could not be deleted completly.\n\n%s'
                    % (shotPath, str(e)),
                )
                result = self.core.popupQuestion(msg, buttons=["Retry", "Cancel"])
                if result == "Cancel":
                    self.core.popup("Deleting shot canceled.")
                    break

    def confirmDelete(self, path):
        title = "⚠️⚠️  SHOT DELETION - EXTREME WARNING  ⚠️⚠️"
        msg = (
            f"YOU ARE ABOUT TO DELETE THE {os.path.basename(path)} SHOT.\n\n This action is **IRREVERSIBLE** and **DANGEROUS**. There is NO undo.\n"
            "The shot will be COMPLETELY REMOVED from the project. ALL references will BREAK. ALL dependent paths will FAIL. "
            "This MAY corrupt scenes, tools, or pipelines. \n Proceed ONLY if you know what you are doing. If you are unsure — CANCEL. \n\n"
            f"DELETION SHOT: {os.path.basename(path)} \n Do you REALLY want to continue?"
        )
        result = self.core.popupQuestion(msg, title=title, icon=QMessageBox.Critical)
        if result == "Yes":
            result2 = self.core.popupQuestion("THE SHOT WILL BE REMOVED. Confirm: Action ireversible")
            if result2 == "Yes":
                self.deleteShot(path)
                self.core.pb.refreshUI()
                print("Entity deleted")
            else:
                return
        else:
            return

    def shotActionPanel(self, origin, menu, index):
        cItem = origin.tw_tree.itemFromIndex(index)
        if cItem is None:
            path = self.core.assetPath
        else:
            path = cItem.data(0, Qt.UserRole)["path"][0]

        print(f"INFO shot sending path: {path}")
        action = QAction("Create Shot l2", origin)
        action.triggered.connect(lambda: self.openCreateShotDlg(origin, path))

        btn = QPushButton("Delete Shot")
        btn.setStyleSheet("""QPushButton { background-color: rgba(255, 0, 0, 0.2);}
        QPushButton:hover {background-color: rgba(255, 0, 0, 0.4);}""")
        btn.clicked.connect(lambda: self.confirmDelete(f"{path}"))

        deleteAction = QWidgetAction(origin)
        deleteAction.setDefaultWidget(btn)

        hasId = False
        for act in menu.actions():
            if act.text() == "Omit Shot":
                hasId = True
                break

        btnView = QAction("View Shot USD")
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
