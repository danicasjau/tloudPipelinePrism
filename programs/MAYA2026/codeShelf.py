import sys, os
script_path = r'P:\\VFX_Project_30\\2LOUD\\Spotlight\\00_Pipeline\\Plugins\\tloud\\Scripts\\studioPrograms\\Programs\\MAYA2026\\tscripts'


if script_path not in sys.path:
    sys.path.append(script_path)

import asset_import
print("Asset Importing")
asset_import.run()

# ----------------------------------------

import sys, os
script_path = r'P:\\VFX_Project_30\\2LOUD\\Spotlight\\00_Pipeline\\Plugins\\tloud\\Scripts\\studioPrograms\\Programs\\MAYA2026\\tscripts'

if script_path not in sys.path:
    sys.path.append(script_path)

import asset_publish
print("Asset Exporting")
asset_publish.show(pcore)

# ------------------------------------------------------- PRISM NEEDED SHELFS

def prismInit(prismArgs=["noUI"]):
    # prismRoot = os.getenv("PRISM_ROOT")
    
    prismRoot = r"C:\Program Files\Prism2"
    #raise Exception("PRISM_ROOT env var is not defined. Please reinstall the Prism integration")

    import maya.cmds as cmds
    if cmds.about(batch=True):
        try:
            from PySide6 import QtWidgets
        except:
            from PySide2 import QtWidgets

        qapp = QtWidgets.QApplication.instance()
        if not isinstance(qapp, QtWidgets.QApplication):
            print("Cannot create Prism instance because no QApplication exists. To load Prism you can create a QApplication before initilizing mayapy like this: import sys;from PySide2 import QtWidgets;QtWidgets.QApplication(sys.argv)")
            return

        if not qapp:
            QtWidgets.QApplication(sys.argv)

        prismArgs.append("noUI")

    scriptDir = os.path.join(prismRoot, "Scripts")
    print(f"Prism root: {prismRoot}")
    if scriptDir not in sys.path:
        sys.path.append(scriptDir)
        print(f"Append sys path core: {scriptDir}")
    
    print(f"PATH CORE: {scriptDir}")
    import PrismCore
    global pcore
    pcore = PrismCore.PrismCore(app="Maya", prismArgs=prismArgs)
    return pcore



# Prism Save
try:
	pcore = prismInit()
	pcore.saveScene()
except:
	try:
		from PySide6.QtWidgets import *
	except:
		from PySide2.QtWidgets import *
	msg = QMessageBox(QMessageBox.Warning, "Prism Warning", "Failed to load Prism.")
	msg.addButton("Details", QMessageBox.YesRole)
	msg.addButton("Close", QMessageBox.RejectRole)
	msg.exec_()
	button = msg.clickedButton()
	if button and button.text() == "Details":
		try:
			import PrismInit
			prismInitLoaded = True
		except Exception as e:
			prismInitError = e
			prismInitLoaded = False

		try:
			pcoreTest = PrismInit.prismInit(prismArgs=["noUI"])
			prismLoaded = bool(pcoreTest)
		except Exception as e:
			prismError = e
			prismLoaded = False

		if not prismInitLoaded:
			import pkgutil
			pkg = pkgutil.get_loader("PrismInit")
			if not pkg:
				solution = "No PrismInit.py found. Add the Prism integration to Maya in the standalone Prism User Settings window."
			else:
				solution = "Failed to load this file:\n\n%s\n\nError:\n\n%s" % (pkg.path, userSetupError)
		elif not prismLoaded:
			solution = "Prism encountered an error. Please contact the support.\n\n%s" % (prismError)
		else:
			solution = """No problem with Prism could be detected.

			Make sure that the userSetup.py file in your Maya user preferences doesn't contain errors.
			You can check the Maya Output Window for errors and remove all non Prism code from the userSetup.py file.

			If the problems persists please contact the support."""

		QMessageBox.information(None, "Prism", solution)

# Prism Browser
try:
	pcore.projectBrowser()
except:
	try:
		from PySide6.QtWidgets import *
	except:
		from PySide2.QtWidgets import *
	msg = QMessageBox(QMessageBox.Warning, "Prism Warning", "Failed to load Prism.")
	msg.addButton("Details", QMessageBox.YesRole)
	msg.addButton("Close", QMessageBox.RejectRole)
	msg.exec_()
	button = msg.clickedButton()
	if button and button.text() == "Details":
		try:
			import PrismInit
			prismInitLoaded = True
		except Exception as e:
			prismInitError = e
			prismInitLoaded = False

		try:
			pcoreTest = PrismInit.prismInit(prismArgs=["noUI"])
			prismLoaded = bool(pcoreTest)
		except Exception as e:
			prismError = e
			prismLoaded = False

		if not prismInitLoaded:
			import pkgutil
			pkg = pkgutil.get_loader("PrismInit")
			if not pkg:
				solution = "No PrismInit.py found. Add the Prism integration to Maya in the standalone Prism User Settings window."
			else:
				solution = "Failed to load this file:\n\n%s\n\nError:\n\n%s" % (pkg.path, userSetupError)
		elif not prismLoaded:
			solution = "Prism encountered an error. Please contact the support.\n\n%s" % (prismError)
		else:
			solution = """No problem with Prism could be detected.

		Make sure that the userSetup.py file in your Maya user preferences doesn't contain errors.
		You can check the Maya Output Window for errors and remove all non Prism code from the userSetup.py file.

		If the problems persists please contact the support."""

		QMessageBox.information(None, "Prism", solution)

# ---------------------------------------------- EXPORT SHELFS

try:
    pcore.getPlugin("Maya").onShelfClickedExport()
except:
    try:
        from PySide6.QtWidgets import *
    except:
        from PySide2.QtWidgets import *
    msg = QMessageBox(QMessageBox.Warning, "Prism Warning", "Failed to load Prism.")
    msg.addButton("Details", QMessageBox.YesRole)
    msg.addButton("Close", QMessageBox.RejectRole)
    msg.exec_()
    button = msg.clickedButton()
    if button and button.text() == "Details":
        try:
            import PrismInit
            prismInitLoaded = True
        except Exception as e:
            prismInitError = e
            prismInitLoaded = False

        try:
            pcoreTest = PrismInit.prismInit(prismArgs=["noUI"])
            prismLoaded = bool(pcoreTest)
        except Exception as e:
            prismError = e
            prismLoaded = False

        if not prismInitLoaded:
            import pkgutil
            pkg = pkgutil.get_loader("PrismInit")
            if not pkg:
                solution = "No PrismInit.py found. Add the Prism integration to Maya in the standalone Prism User Settings window."
            else:
                solution = "Failed to load this file:\n\n%s\n\nError:\n\n%s" % (pkg.path, userSetupError)
        elif not prismLoaded:
            solution = "Prism encountered an error. Please contact the support.\n\n%s" % (prismError)
        else:
            solution = """No problem with Prism could be detected.

Make sure that the userSetup.py file in your Maya user preferences doesn't contain errors.
You can check the Maya Output Window for errors and remove all non Prism code from the userSetup.py file.

If the problems persists please contact the support."""

        QMessageBox.information(None, "Prism", solution)