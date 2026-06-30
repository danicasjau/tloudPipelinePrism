import os
import re
import hou

PROJECT_PATH = "P:/VFX_Project_30/2LOUD/Spotlight"
TEMPORAL_PATH = "P:/VFX_Project_30/2LOUD/Spotlight/00_Pipeline/temp"

class PathManager:
    def __init__(self):
        self.assetName = ""
        self.assetPath = ""
        self.assetPublishPath = ""
        self.version = "v0001"

    # -------------------------
    # Get Asset Name from HIP file
    # -------------------------
    def getOwnAssetName(self):
        scene_path = hou.hipFile.path()

        if not scene_path or scene_path == "untitled.hip":
            return None  # scene not saved

        file_name = os.path.basename(scene_path)
        return file_name.split("_")[0]

    # -------------------------
    # Find Asset Folder
    # -------------------------
    def findAssetWalk(self):
        if not self.assetName:
            return None

        search_root = os.path.join(PROJECT_PATH, "03_Production", "Assets")

        for root, dirs, files in os.walk(search_root):
            if self.assetName in dirs:
                return os.path.join(root, self.assetName)

        return None

    # -------------------------
    # Get Next Version (v0001 → v0002)
    # -------------------------
    def getAssetVersion(self):
        mesh_export_path = os.path.join(self.assetPath, "Export", "Mesh")

        if not os.path.exists(mesh_export_path):
            return "v0001"

        versions = []
        for name in os.listdir(mesh_export_path):
            if re.match(r"v\d{4}", name):
                versions.append(int(name[1:]))

        if not versions:
            return "v0001"

        next_version = max(versions) + 1
        return f"v{next_version:04d}"

    # -------------------------
    # Publish Path
    # -------------------------
    def getAssetPublishPath(self, method="mesh"):
        if method.lower() == "mesh":
            return os.path.join(
                self.assetPath,
                "Export",
                "Mesh"
            )
        return None

    # -------------------------
    # Setup All Paths
    # -------------------------
    def setPaths(self):
        self.assetName = self.getOwnAssetName()
        if not self.assetName:
            hou.ui.displayMessage("Scene not saved. Cannot resolve asset.")
            return

        self.assetPath = self.findAssetWalk()
        if not self.assetPath:
            hou.ui.displayMessage(f"Asset '{self.assetName}' not found.")
            return

        self.version = self.getAssetVersion()
        self.assetPublishPath = self.getAssetPublishPath()


    def get_relative_path(self, asset_path):
        base_path = r"P:/VFX_Project_30/2LOUD/Spotlight/03_Production/Assets"
        asset_normalized = asset_path.replace('\\', '/')
        base_normalized = base_path.replace('\\', '/')
        
        if not base_normalized.endswith('/'):
            base_normalized += '/'
        
        if asset_normalized.startswith(base_normalized):
            return asset_normalized[len(base_normalized):]
        
        raise ValueError(f"'{asset_path}' is not under base path '{base_path}'")


    def createVersions(self):
        product = "enviorment"
        tempName = f"{self.assetName}_{product}.usda"
        temporalExportPath = os.path.join(TEMPORAL_PATH, tempName)

        entity = {
            'type': 'asset',
            'asset_path': self.get_relative_path(self.assetPath)
        }

        productInfo = pcore.products.ingestProductVersion([temporalExportPath], entity, product)
        self.masterPath = pcore.products.updateMasterVersion(str(productInfo["createdFiles"][0]))
        return None


def main():
    print("Starting pre-export process...")
    path_manager = PathManager()
    path_manager.setPaths()
    path_manager.createVersions()
    print("Ending pre-export process...")
    return None

main()