import os
import hou

PROJECT_PATH = r"P:\VFX_Project_30\2LOUD\Spotlight\03_Production\Assets"

PRODUCT_FORMAT = {
    "asset":    "usda",
    "geometry": "usdc",
    "sceneAssembly": "usdc",
    "lookdev":  "usdc"
}

class AssetImport:
    def __init__(self, asset_name, product):
        self.asset_name = asset_name
        self.product = product

    def filename(self):
        ext = PRODUCT_FORMAT.get(self.product, "usdc")
        return f"{self.asset_name}_{self.product}_master.{ext}"

    def path(self):
        for root, _dirs, files in os.walk(PROJECT_PATH):
            if self.filename() in files:
                return os.path.join(root, self.filename())
        return None



def getAssetPath(assetName, assetProduct):
    asset_import = AssetImport(assetName, assetProduct)
    path = asset_import.path()
    if path:
        print(f"INFO: Found asset at {path}")
        return path
    else:
        print(f"WARNING: Asset '{assetName}' with product '{assetProduct}' not found.")
        return None

def updateParentsFromOwnParms():
    node = hou.node("../pathsetter")
    parent = node.parent()

    asset_parm = parent.parm("assetname")
    product_parm = parent.parm("product")

    assetName = asset_parm.eval()
    assetProduct = product_parm.eval()

    path = getAssetPath(assetName, assetProduct)
    parent.parm("assetpths").set(path or "")
    print(assetName)
    print(assetProduct)

updateParentsFromOwnParms()