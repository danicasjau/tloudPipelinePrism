import maya.cmds as cmds
import maya.utils as utils

def disable_shelf_saving():
    cmds.optionVar(intValue=('saveSelectedShelves', 0))
    cmds.optionVar(intValue=('saveLayoutsOnExit', 0))
    cmds.optionVar(intValue=('saveAllPreferencesOnExit', 0))
    cmds.saveAllShelves(uiConfiguration=False)

utils.executeDeferred(disable_shelf_saving)

print("--- [MI CONFIGURACIÓN] userSetup.py cargado correctamente ---")
