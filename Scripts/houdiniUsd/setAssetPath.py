import hou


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

def getAssetPath(assetName, assetProduct):

    assetPath = f"{projectPath}/assets/{assetProduct}/{assetName}"

    return assetPath

