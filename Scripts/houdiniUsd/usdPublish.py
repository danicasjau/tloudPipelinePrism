
import hou
import os
import re

try: 
    PROJECT_PATH = pcore.projectPath
except:
    PROJECT_PATH = r"P:\VFX_Project_30\2LOUD\Spotlight"


def get_relative_path(asset_path):
    base_path = r"P:/VFX_Project_30/2LOUD/Spotlight/03_Production/Assets"
    asset_normalized = asset_path.replace('\\', '/')
    base_normalized = base_path.replace('\\', '/')
    
    if not base_normalized.endswith('/'):
        base_normalized += '/'
    
    if asset_normalized.startswith(base_normalized):
        return asset_normalized[len(base_normalized):]
    
    raise ValueError(f"'{asset_path}' is not under base path '{base_path}'")

class pathManager:
    def __init__(self):
        self.assetName = ""
        self.assetPath = ""
        self.temporalPath = r"P:\VFX_Project_30\2LOUD\Spotlight\00_Pipeline\temp"
        self.version = "v0001"

    def getOwnAssetName(self):
        scene_path = hou.hipFile.path()
        if not scene_path:
            return None  # scene not saved
        file_name = os.path.basename(scene_path)
        return file_name.split("_")[0]

    def findAssetWalk(self):
        if not self.assetName:
            return None

        for root, dirs, files in os.walk(
            os.path.join(PROJECT_PATH, "03_Production", "Assets")
        ):
            if self.assetName in dirs:
                return os.path.join(root, self.assetName)

        return None

    def getAssetVersion(self):
        mesh_export_path = os.path.join(self.assetPath, "Export", "mesh")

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

    def setPaths(self):
        self.assetName = self.getOwnAssetName()
        if not self.assetName:
            pcore.popup("Scene not saved. Cannot resolve asset.")
            return

        self.assetPath = self.findAssetWalk()
        if not self.assetPath:
            pcore.popup(f"Asset '{self.assetName}' not found.")
            return

        self.version = self.getAssetVersion()


class TwoLoudHouAssetExport():
    def __init__(self):
        self.paths = pathManager()
        self.paths.setPaths()
        self.product = "sceneassembly"
        self.fileFormat = "usda"

    def configureUsdRop(self):
        print("Configuring usd rop")
        node = hou.node("../usd_pub")
        exportPath = f"{self.paths.assetPath}\\export.{self.fileFormat}"
        node.parm("lopoutput").set(exportPath)
        return exportPath
    
    def exportUsd(self):
        expath = self.configureUsdRop()
        node = hou.node("../usd_pub")
        node.parm("execute").pressButton()
        return expath
    
    def exportUsdTemporal(self):

        expath = f"{self.paths.temporalPath}\\export.{self.fileFormat}"
        
        node = hou.node("../usd_pub")
        node.parm("lopoutput").set(expath)

        namenode = hou.node("../envname")
        namenode.parm("primpath").set(f"/{self.paths.assetName}")

        node.parm("execute").pressButton()
        return expath
    
    def setCorrectProduct(self):
        node = hou.node("..")
        self.productID = node.parm("product").eval()
        products = ["geometry", "environment", "sceneassembly"]
        self.product = products[int(self.productID)]
        
    def displayPublishInfo(self, result):
        parentnode = hou.node("..")
        sep = " :>> "
        parentnode.parm("infoms").set(f"Asset{sep}{self.paths.assetName} \n Status{sep}{result}\n Export{sep}{self.paths.assetPath}\n Product{sep}{self.product}\n")

    def publish(self):
        try:
            entity = {
                'type': 'asset',
                'asset_path': get_relative_path(self.paths.assetPath)
            }

            self.setCorrectProduct()

            filesToDelete = []

            astName = f"{self.paths.assetName}_{self.product}_temp"

            file_path = self.exportUsdTemporal()
            productInfo = pcore.products.ingestProductVersion([file_path], entity, self.product)
            print(f"{entity}")
            print(f"Debug 01: {productInfo}")
            self.masterPath = pcore.products.updateMasterVersion(str(productInfo["createdFiles"][0]))
            filesToDelete.append(file_path)

            for f in filesToDelete:
                try:
                    if os.path.exists(f):
                        #os.remove(f)
                        pass
                except Exception as e:
                    pcore.popup(f"Failed to delete temp file {f}: {e}")
            self.displayPublishInfo("Correct")
        except Exception as e:
            self.displayPublishInfo(f"Error: {e}")



def main():
    astExporter = TwoLoudHouAssetExport()
    astExporter.publish()


main()