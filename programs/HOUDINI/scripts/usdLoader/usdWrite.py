# ///////////////////////////////////////////////////////////////////////////////////////
# Save To Disk - by 2LOUD - dev. Roger Armengol Martí
# ///////////////////////////////////////////////////////////////////////////////////////

# v.7.1





"""
Docstring for saveToDisk

This Code is copied into a custom houdini HDA (a custom node in houdini).

This Code allows the node to automatically change the path which houdini should wirte the USD to.

"""








import os
import json
import hou
import re
import json












# ========================================
# Load Config
# ========================================

def load_config(config_path):
    try:
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"Config file not found:\n{config_path}")
        with open(config_path, "r") as f:
            return json.load(f)
    except Exception as e:
        hou.ui.displayMessage(f"Failed to load config:\n{str(e)}", severity=hou.severityType.Error)
        return {}


SCRIPT_DIR = r"P:/VFX_Project_30/2LOUD/Spotlight/00_Pipeline/Plugins/tloud/Scripts/studioPrograms/Programs/HOUDINI/scripts/usdLoader"
CONFIG_PATH = os.path.join(SCRIPT_DIR, "usdLoader_configs.json")
CONFIG = load_config(CONFIG_PATH)






# ========================================
# Automation Functions
# ========================================

def getMasterDir(productDir):
    masterDir = os.path.join(productDir, "master")

    try:
        if not os.path.exists(masterDir):
            os.makedirs(masterDir)
    except Exception as e:
        hou.ui.displayMessage(
            f"Could not create master directory:\n{masterDir}\n\n{e}",
            severity=hou.severityType.Error
        )

    return masterDir



def getLatestVersion (productDir):
    try:
        return sorted(
            entry for entry in os.listdir(productDir)
            if os.path.isdir(os.path.join(productDir, entry))
        )
    except FileNotFoundError:
        hou.ui.displayMessage(f"Path does not exist: {productDir}", severity=hou.severityType.Error)
    except NotADirectoryError:
        hou.ui.displayMessage(f"Not a directory: {productDir}", severity=hou.severityType.Error)




def getNextVersion(productDir):
    try:
        # Create base directory if it doesn't exist
        if not os.path.exists(productDir):
            os.makedirs(productDir)

        # Find existing versions
        versions = []
        pattern = re.compile(r"^v(\d+)$")

        for entry in os.listdir(productDir):
            fullPath = os.path.join(productDir, entry)
            if os.path.isdir(fullPath):
                match = pattern.match(entry)
                if match:
                    versions.append(int(match.group(1)))

        # Determine next version
        nextVersion = max(versions, default=0) + 1
        nextFolder = f"v{nextVersion:04d}"
        nextPath = os.path.join(productDir, nextFolder)

        # Create the next version folder
        if not os.path.exists(nextPath):
            os.mkdir(nextPath)

        return nextPath, nextFolder

    except Exception as e:
        hou.ui.displayMessage(
            f"Could not process path:\n{productDir}\n\n{e}",
            severity=hou.severityType.Error
        )




def writeJson(path, version, assetDir, user, userName, comment):

    from datetime import datetime

    # Current Date
    currentDateTime = datetime.now().strftime("%d.%m.%y %H:%M:%S")
    
    # JSON structure
    data = {
        "asset": currentAsset,
        "asset_path": assetDir,
        "paths": [
            assetDir
        ] * 5,  # repeats the path 5 times
        "type": "asset",
        "project_path": projectDir,
        "product": departmentTag,
        "user": user,
        "version": version,
        "comment": comment,
        "username": userName,
        "date": currentDateTime,
        "dependencies": [],
        "externalFiles": []
    }

    jsonFilePath = os.path.join(path, "versioninfo.json")

    # Write to JSON file
    with open(jsonFilePath, "w") as json_file:
        json.dump(data, json_file, indent=4)



# ========================================
# Directories / Variables / Options
# ========================================


# Load Base Configs
defaultProjectDir = CONFIG["project"]["projectDirectory"]

projectDir = defaultProjectDir
houidniStudioProgramsDir = CONFIG["project"]["houiniCustomBuild"]

assetsClassList = CONFIG["project"]["assetClassList"]
assetClass = assetsClassList[0] # THIS IS HARD CODED, MUST BE CHANGED TO UI INTERACTION TO GET FULL EXPANDABILITY BETWEEN ASSETS - X - X - X -

department_map = CONFIG["departments"]

#Get Directory Pieces from file
currentDir = os.path.dirname(hou.hipFile.path())
splitCurrentDir = currentDir.split("/")

# Asset Info Json
ASSETINFO_PATH = os.path.join(projectDir, "00_Pipeline", "Assetinfo", "assetInfo.json") # Get the config path
ASSETINFO = load_config(ASSETINFO_PATH) # Create config variable to acces info

# Department
currentDepartment = splitCurrentDir[-2]
departmentTag = department_map.get(currentDepartment, "Unknown") 


# Asset Dir / Name
assetDir = (currentDir.split("Scenefiles"))[0]
currentAsset = (assetDir.split("/"))[-2]


# Directories
products = os.path.join(assetDir, "Export")
sceneFiles = os.path.join(assetDir, "SceneFiles")

# Products
product_assetDir = os.path.join(products, CONFIG["products"]["asset"])
product_geometryDir = os.path.join(products, CONFIG["products"]["geometry"])
product_meshDir = os.path.join(products, CONFIG["products"]["mesh"])
product_texturesDir = os.path.join(products, CONFIG["products"]["textures"])
product_materialDir = os.path.join(products, CONFIG["products"]["materials"])
product_bindingDir = os.path.join(products, CONFIG["products"]["binding"])


# User
pcUsername = os.environ.get("USERNAME").lower()
pcUsernameSplit = pcUsername.split(".")
userName = pcUsernameSplit[0]
user = userName[:3]   





# ========================================
# Functions
# ========================================











def changeUI(usdWriteNode):

    # Get Current Department
    department = usdWriteNode.parm("depMenu").eval() # Get the info on this parameter, returns an int (0 to X)

    # Show Paths
    usdWriteNode.parm("hideGeoPath").set(1)  # Hide
    usdWriteNode.parm("hideMtlPath").set(1)  # Hide
    usdWriteNode.parm("hideBindPath").set(1)  # Hide


    # Show on Department
    if department == 1:
        usdWriteNode.parm("hideGeoPath").set(0) # Show Geo Path

    if department == 2:
        usdWriteNode.parm("hideMtlPath").set(0) # Show MTL Path

        usdWriteNode.parm("hideBindPath").set(0) # Show Bind Path





def autoPaths(usdWriteNode):

    # Create AUTO paths
    geoPath = product_geometryDir.replace((f"{(CONFIG['project']['projectDirectory'])}"),"$PRISM_JOB") # Force Relative
    mtlPath = product_materialDir.replace((f"{(CONFIG['project']['projectDirectory'])}"),"$PRISM_JOB") # Force Relative
    bindPath = product_bindingDir.replace((f"{(CONFIG['project']['projectDirectory'])}"),"$PRISM_JOB") # Force Relative

    # Set Paths
    usdWriteNode.parm("geo").set(geoPath) # Set Geo Path
    usdWriteNode.parm("mtl").set(mtlPath) # Set Mtl Path
    usdWriteNode.parm("bind").set(bindPath) # Set Bind Path
    



def updateAssetInfo(department):

    try:
        selectedNode = hou.selectedNodes()[0]
    except:
        hou.ui.displayMessage("Select the export node")
    
    geoVariants = 0
    mtlVariants = 0

    if department == 1: # GEO
        pass

    LOPs = hou.node("/stage")

    # Check For Existing nodes
    existingNodes = LOPs.allSubChildren()
    for node in existingNodes:
        nodeTypeName = node.type().name()
        if nodeTypeName == "sopimport" and node in selectedNode.inputAncestors():
            geoVariants += 1
        if nodeTypeName == "assignmaterial" and node in selectedNode.inputAncestors():
            mtlVariants += 1

    
    
    cleanedPath = assetDir.split(projectDir.replace("\\","/"))[-1] # Replace the slash by the other format
    cleanedPath = (cleanedPath[1:-1]).replace("/", "\\") # Get rid of the first and last slashes


    # Check if the asset exists
    ASSETINFO.setdefault("assets", {})
    ASSETINFO["assets"].setdefault(currentAsset, {})
    ASSETINFO["assets"][currentAsset].setdefault("metadata", {})

    # Update metadata without deleting old info
    if department == 1:
        ASSETINFO["assets"][currentAsset]["metadata"]["geoVariants"] = {
            "value": str(geoVariants),
            "show": True
        }

    if department == 2:
        ASSETINFO["assets"][currentAsset]["metadata"]["mtlVariants"] = {
            "value": str(mtlVariants),
            "show": True
        }

    # Save back to file
    with open(ASSETINFO_PATH, "w") as f:
        json.dump(ASSETINFO, f, indent=4)






def saveToDisk(usdWriteNode):

    # Get Department
    department = usdWriteNode.parm("depMenu").eval() # Get the info on this parameter, returns int (0  Asset, 1 Geo. 2 Mtl & Bind)

    # Set Paths
    if department == 1:

        geoUserPath = usdWriteNode.parm("geo").eval() # Get geo user path

        geoMasterPath = getMasterDir(geoUserPath) # Get Master Dir

        geoVersionPath, geoVersionNumber = getNextVersion(geoUserPath) # Get Next Version Dir, get only the path
    
    if department == 2:

        mtlUserPath = usdWriteNode.parm("mtl").eval() # Get mtl user path
        bindUserPath = usdWriteNode.parm("bind").eval() # Get bind user path

        mtlMasterPath = getMasterDir(mtlUserPath) # Get Master Dir
        bindMasterPath = getMasterDir(bindUserPath) # Get Master Dir

        mtlVersionPath, mtlVersionNumber = getNextVersion(mtlUserPath) # Get Next Version Dir, get only the path
        bindVersionPath, bindVersionNumber = getNextVersion(bindUserPath) # Get Next Version Dir, get only the path





    # Get Nodes Inside USD WRITE
    nodes = usdWriteNode.children()

    # Nodes Initialize
    geoMasterWriteNode = None
    geoVersionWriteNode = None
    mtlMasterWriteNode = None
    mtlVersionWriteNode = None
    bindMasterWriteNode = None
    bindVersionWriteNode = None

    # Distribute nodes based on type
    for node in nodes:
        node_type = node.name()  # get the node type name as a string

        node.allowEditingOfContents(True) # Allow editing

        if node_type == "write_geo_master":
            geoMasterWriteNode = node
        elif node_type == "write_geo_version":
            geoVersionWriteNode = node
        elif node_type == "write_mtl_master":
            mtlMasterWriteNode = node
        elif node_type == "write_mtl_version":
            mtlVersionWriteNode = node
        elif node_type == "write_bind_master":
            bindMasterWriteNode = node
        elif node_type == "write_bind_version":
            bindVersionWriteNode = node



    # Set Paths and files by department
    if department == 1: # GEO
        
        # Set USD Paths
        geoMasterWriteNode.parm("lopoutput").set((os.path.join(geoMasterPath, (f"{currentAsset}_geometry_master{(CONFIG['fileExtension']['usdGeo'])}"))))
        geoVersionWriteNode.parm("lopoutput").set((os.path.join(geoVersionPath, (f"{currentAsset}_geometry_{geoVersionNumber}{(CONFIG['fileExtension']['usdGeo'])}"))))

        # Execute all buttons
        geoMasterWriteNode.parm("execute").pressButton() # Write File
        geoVersionWriteNode.parm("execute").pressButton() # Write File

        # Get Comment
        comment = (hou.ui.readInput("Comment:"))[1]

        # Write Jsons
        writeJson(geoMasterPath, geoVersionNumber, assetDir, user, userName, comment)
        writeJson(geoVersionPath, geoVersionNumber, assetDir, user, userName, comment)

        hou.ui.displayMessage("Asset Exported Succesfully") # Confirmation Message
    
    if department == 2: # MATERIAL AND BINDING

        # Get LOPs Context
        LOPs = hou.node("/stage")

        # Get All Nodes
        existingNodes = LOPs.allSubChildren()

        # Create Empty List
        geoReferenceNodes = []

        # Create Empty Var
        confgLayerNode = None

        # Check if it has that name and save it in the variable
        for node in existingNodes:  
            if "_geometry_REFERENCE" in node.name():
                geoReferenceNodes.append(node)
            if "_MATERIAL_LYR" in node.name():
                confgLayerNode = node
        
        # Set USD Path and extension
        bindMasterWriteNode.parm("lopoutput").set((os.path.join(bindMasterPath, (f"{currentAsset}_binding_master{(CONFIG['fileExtension']['usdBind'])}"))))
        bindVersionWriteNode.parm("lopoutput").set((os.path.join(bindVersionPath, (f"{currentAsset}_binding_{bindVersionNumber}{(CONFIG['fileExtension']['usdBind'])}"))))

        # Set Bypass On Geo Node
        for geoRefNode in geoReferenceNodes:
            geoRefNode.bypass(True)

        # Change the Material Path Before Execute Button
        confgLayerNode.parm("savepath").set(((os.path.join(mtlMasterPath, (f"{currentAsset}_materials_master{(CONFIG['fileExtension']['usdMtl'])}")))))

        # Exectute Master Button on BIND
        bindMasterWriteNode.parm("execute").pressButton() # Write File

        # Change the Material Path Before Execute Button
        confgLayerNode.parm("savepath").set(((os.path.join(mtlVersionPath, (f"{currentAsset}_materials_{mtlVersionNumber}{(CONFIG['fileExtension']['usdMtl'])}")))))

        # Exectute Version Button on BIND
        bindVersionWriteNode.parm("execute").pressButton() # Write File

        # Get Comments
        comment = (hou.ui.readInput("Comment:"))[1]

        # Write All Jsons
        writeJson(mtlMasterPath, mtlVersionNumber, assetDir, user, userName, comment)
        writeJson(mtlVersionPath, mtlVersionNumber, assetDir, user, userName, comment)
        writeJson(bindMasterPath, bindVersionNumber, assetDir, user, userName, comment)
        writeJson(bindVersionPath, bindVersionNumber, assetDir, user, userName, comment)

        hou.ui.displayMessage("Asset Exported Succesfully") # Confirmation Message
    
        
    updateAssetInfo(department)

