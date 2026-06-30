# ///////////////////////////////////////////////////////////////////////////////////////
# window - Standalone USD viewer window launcher application
# by 2LOUD - Entry point for launching USD viewer with Hydra rendering
# ///////////////////////////////////////////////////////////////////////////////////////

import sys

# =======================================
# Variables
# =======================================
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

sys.path.append(tVars.PRISM_PYSIDE_PATH)
sys.path.append(tVars.NUKE_PATH)

from Addons.PrismUSDviewer.tviewer import TViewer
from Addons.PrismUSDviewer.setScene import getUsdScene
from PySide6 import QtWidgets, QtCore

usdPath = tVars.placeHolderUsd

app = QtWidgets.QApplication(sys.argv)
viewer = TViewer(stage=getUsdScene(usdPath))
viewer.resize(QtCore.QSize(700, 950))
viewer.show()
viewer.view.updateView(resetCam=False, forceComputeBBox=True)
sys.exit(app.exec())