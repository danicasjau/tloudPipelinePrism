# ///////////////////////////////////////////////////////////////////////////////////////
# usdPanel - USD viewer panel integration for Prism project browser
# by 2LOUD - Embeds Hydra USD viewer as a Prism panel widget with scene loading
# ///////////////////////////////////////////////////////////////////////////////////////
from PySide6.QtCore import *   
from PySide6.QtGui import *
from PySide6.QtWidgets import *

from PySide6.QtCore import QThread, Signal


from PrismUtils.Decorators import err_catcher_plugin as err_catcher # pyright: ignore[reportMissingImports]
from PrismUtils import PrismWidgets # pyright: ignore[reportMissingImports]

from Addons.PrismUSDviewer import tviewer
from Addons.PrismUSDviewer import setScene
from Addons.PrismUSDviewer import usdRefView

import os

# =======================================
# Variables
# =======================================
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

EXAMPLE_USD_PATH = tVars.placeHolderUsd

class usdViewerOnPrism():
    def __init__(self, core):
        self.core = core
        self.usdviewer = None

    def updateUsdViewer(self, path=None):
        if not path:
            return
        
        assetName = os.path.basename(path)
        fullPath = os.path.join(path, "Export", "asset", "master", f"{assetName}_asset_master.usda")

        if not os.path.exists(fullPath):
            fullPath = os.path.join(path, "Export", "environment", "master", f"{assetName}_environment_master.usda")

        if self.usdviewer:
            self.usdviewer.reopenStage(fullPath)

    def showUsdPanel(self):
        print("Starting to show panel of USD for PRISM")

        if self.usdviewer != None:
            return

        item_widget = QWidget()
        item_widget.setObjectName("usdViewerItem")
        item_widget.setLayoutDirection(Qt.LeftToRight)

        # --- Top label ---
        usd_versionRight = QLabel("USD VIEWER")
        usd_versionRight.setObjectName("usd_versionLabel")
        usd_versionRight.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        # --- USD Viewer ---
        self.usdviewer = tviewer.TViewer(stage=setScene.getUsdScene(EXAMPLE_USD_PATH))
        self.usdviewer.setBaseSize(400, 400)   # use this instead of resize()

        self.usdviewer.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding
        )

        self.usdviewer.view.updateView(resetCam=False, forceComputeBBox=True)

        # --- Vertical layout ---
        layout = QVBoxLayout(item_widget)
        layout.addWidget(usd_versionRight, alignment=Qt.AlignRight)
        layout.addWidget(self.usdviewer)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.setSpacing(4)


        # def showUsdReferences(self):
        print("Starting to show panel of USD references for PRISM")

        # Initialize your USD Reference Viewer
        self.usdRefViewer = usdRefView.UsdReferenceViewer(EXAMPLE_USD_PATH)

        self.usdRefViewer.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Expanding
        )

        # --- Vertical layout ---
        layout.addWidget(self.usdRefViewer)
        item_widget.setLayout(layout)

        # Add the viewer to your existing product browser layout
        #self.core.pb.productBrowser.verticalLayout_2.addWidget(item_widget)
        self.core.pb.productBrowser.splitter1.addWidget(item_widget)
        #self.core.pb.productBrowser.verticalLayout_2.addWidget(self.usdviewer)
