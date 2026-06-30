# ///////////////////////////////////////////////////////////////////////////////////////
# setScene - USD scene loading and flattening utilities for viewer
# by 2LOUD - Handles USD stage initialization and file caching
# ///////////////////////////////////////////////////////////////////////////////////////

from Addons.PrismUSDviewer.usdt import Usd, UsdUtils
import os
import sys
import tempfile
import shutil

def getUsdSceneStatic(path=None):
    if not path:
        return None # might change for a given path, but we want to avoid errors if not provided

    if not os.path.exists(path):
        print("ERROR: USD Scene file path not found:", path)
        sys.exit(1)

    with Usd.StageCacheContext(UsdUtils.StageCache.Get()):
        stage = Usd.Stage.Open(path)
        
    return stage

def getUsdScene(path=None):
    if not path:
        return None # might change for a given path, but we want to avoid errors if not provided

    if not os.path.exists(path):
        print("ERROR: USD Scene file path not found:", path)
        sys.exit(1)

    # Open original just long enough to flatten
    with Usd.StageCacheContext(UsdUtils.StageCache.Get()):
        source_stage = Usd.Stage.Open(path)

    # Flatten resolves ALL references/payloads into a single in-memory layer
    flat_layer = source_stage.Flatten()

    # Release file locks by deleting the reference
    del source_stage

    # Load flattened layer into a new in-memory stage - no files locked
    memory_stage = Usd.Stage.Open(flat_layer)

    return memory_stage