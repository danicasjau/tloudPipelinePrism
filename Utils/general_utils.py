from PySide6.QtWidgets import *
import os

class message():
    def __init__(self):
        self.messageType = 1

        self.messageTitle = ""
        self.messageBody = ""

    def extremeAssetDelationFastMesage(self, path):
        self.messageTitle =  "⚠️⚠️  ASSET DELATION - EXTREME WARNING  ⚠️⚠️"
        self.messageBody = (
            f"YOU ARE ABOUT TO DELETE THE {os.path.basename(path)} ASSET.\n\n"
            "This action is **IRREVERSIBLE** and **DANGEROUS**. "
            "There is NO undo.\n"
            "The asset will be COMPLETELY REMOVED from the project. "
            "ALL references will BREAK. "
            "ALL dependent paths will FAIL. "
            "This MAY corrupt scenes, tools, or pipelines. \n"
            "Proceed ONLY if you know what you are doing. "
            "If you are unsure — CANCEL. \n\n"
            f"DELETION ASSET: {os.path.basename(path)} \n"
            "Do you REALLY want to continue?"
        )
        result = self.core.popupQuestion(self.messageBody, title=self.messageTitle, icon=QMessageBox.Critical)
        if result == "Yes":
            result2 = self.core.popupQuestion("THE ASSET WILL BE REMOVED. Confirm: Action ireversible")
            if result2 == "Yes":
                self.deleteAsset(path)
                self.core.pb.refreshUI()
                print("Entity deleted")