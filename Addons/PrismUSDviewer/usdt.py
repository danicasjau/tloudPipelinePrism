# ///////////////////////////////////////////////////////////////////////////////////////
# usdt - USD loader and configuration module for PySide6/Houdini integration
# by 2LOUD - Handles USD initialization, path setup, and Hydra viewer integration
# ///////////////////////////////////////////////////////////////////////////////////////

"""
Loads USD
"""

import sys
import os 

# =======================================
# Variables
# =======================================
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

try:
    sys.path.append(tVars.PRISM_PYSIDE_PATH)
    sys.path.append(tVars.HOUDINI_BIN)
except Exception as e:
    print("Error appending paths for PySide or Houdini:", e)

sys.path.append(tVars.CUSTOM_ENV_LIBS)


USD_ROOT = tVars.USD_ROOT

# Ensure Python bindings are found
usd_python = os.path.join(USD_ROOT, "lib", "python")
if usd_python not in sys.path:
    sys.path.insert(0, usd_python)

# Ensure DLLs and plugins are found
usd_bin = os.path.join(USD_ROOT, "bin")
usd_lib = os.path.join(USD_ROOT, "lib")
os.environ["PATH"] = usd_bin + ";" + usd_lib + ";" + os.environ.get("PATH", "")

os.environ["PXR_PLUGINPATH_NAME"] = os.path.join(USD_ROOT, "plugin")

from pxr import Usd, UsdSkel, Sdf, Gf, Vt, UsdGeom, UsdUtils, UsdImagingGL, Ar, UsdAppUtils, UsdLux, UsdShade
from pxr.Usd import TimeCode
from pxr.Usdviewq.stageView import StageView
from pxr.Usdviewq import appController, rootDataModel

print("USD version:", Usd.GetVersion())