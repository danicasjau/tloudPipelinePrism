# ///////////////////////////////////////////////////////////////////////////////////////
# Prism_tloudPipeline_Functions - Main Prism plugin functions for tloud pipeline
# by 2LOUD - Handles menu setup, file opening, and integration with DCC applications
# ///////////////////////////////////////////////////////////////////////////////////////
# -*- coding: utf-8 -*-
#
####################################################
#
# PRISM - Pipeline for animation and VFX projects
#
# www.prism-pipeline.com
#
# contact: contact@prism-pipeline.com
#
####################################################
#
#
# Copyright (C) 2016-2023 Richard Frangenberg
# Copyright (C) 2023 Prism Software GmbH
#
# Licensed under GNU LGPL-3.0-or-later
#
# This file is part of Prism.
#
# Prism is free software: you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# Prism is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with Prism.  If not, see <https://www.gnu.org/licenses/>.

import sys
import os
import json
import getpass
import subprocess

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

try:
    from PySide6.QtCore import *   
    from PySide6.QtGui import *
    from PySide6.QtWidgets import *

    from PySide6.QtCore import QThread, Signal

except:
    from qtpy.QtCore import *    # pyright: ignore[reportMissingImports]
    from qtpy.QtGui import * # pyright: ignore[reportMissingImports]
    from qtpy.QtWidgets import * # pyright: ignore[reportMissingImports]

    from qtpy.QtCore import QThread, Signal # pyright: ignore[reportMissingImports]

from PrismUtils.Decorators import err_catcher_plugin as err_catcher # pyright: ignore[reportMissingImports]

# Custom Imports
from Utils.APIs.discord import discord_notifier
from userManager.userWindow import ConfigDrivenWindow
from dataBase import connectionStatus, dataBaseOperations
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()


from astCreation import assetActions
from Utils.entityCreation.Shots import shotActions

from Prism_tloudPipeline_Variables import tloudVariables
from Addons.BackUpManager.backup import SafeCopyApp

import Addons.BeatifulPrism.beatifulPrism as bp

class Prism_tloudPipeline_Functions(object):
    def __init__(self, core, plugin):
        self.core = core
        self.plugin = plugin
        print(self.plugin)
        self.usdPanel = None # to properly debug usd panel show off
        self.backUpManager = None

        


        self.tvars = tloudVariables()
        print(tVars.banner)
        dataBase_pluginRoot = tVars.PLUGIN_SETTINGS['plugins']['dataBase']
        self.db_ops = dataBaseOperations.operations(dataBase_pluginRoot)

        checkConnectionActivation = False

        # Initialize Beatiful Prism
        self.beatifulP = None

        # Initialize Sub Plugins
        self.core.registerCallback("onProjectBrowserStartup", self.setUser, plugin=self)

        #Project Browser Startup
        self.core.registerCallback("onProjectBrowserStartup", self.onProjectBrowserStartup, plugin=self)

        # Check Connection And Status
        if checkConnectionActivation:
            self.core.registerCallback("onProjectBrowserStartup", self.checkConnectionStatus, plugin=self)

        # Asset Creation
        self.core.registerCallback("openPBAssetContextMenu", self.assetAction, plugin=self)

        self.core.registerCallback("openPBShotContextMenu", self.shotCreation, plugin=self)

        # BackUp Manager
        # self.core.registerCallback('onProjectBrowserStartup', self.startBackupManager, plugin=self)

        # Fetch new user data
        self.core.registerCallback('onProjectBrowserStartup', self.updateUserData, plugin=self)

        # self.core.registerCallback('productSelectorContextMenuRequested', self.productAction, plugin=self)

        # self.core.registerCallback('onProjectBrowserShow', self.afterGuiLoaded, plugin=self)
        
        # callback of open files the openFile function
        self.core.plugins.monkeyPatch(self.core.openFile, self.openFile, self, force=True)

    # if returns true, the plugin will be loaded by Prism
    @err_catcher(name=__name__)
    def isActive(self):
        return True

    # =======================================
    # Menu Creation
    # =======================================

    """
    This part of the code is where all the menus are created.
    Then specific functions are called, this are only to call the subPlugins. (DO NOT WRITE CODE HERE, ONLY MENU AND CALLBACKS)
    """

    def onProjectBrowserStartup(self, origin):
        for act in list(origin.menubar.actions()):
            menu = act.menu()
            title = menu.title() if menu else act.text()
            if title in ["Send feedback...", "Help"]:
                if menu:
                    menu.clear()
                else:
                    origin.menubar.removeAction(act)

        self.generateMenus(origin=origin)

        origin.labelTitleLoud = QLabel("2LOUD PRISM")
        
    def generateMenus(self, origin):

        # --------------------
        # Discord Menu
        # --------------------

        #origin.discordMenu = QMenu("🎮Discord")
        #origin.discordMenu.addAction("Send Test Message", lambda: self.discord_testMessage())
        #origin.menubar.addMenu(origin.discordMenu)


        origin.developerMode = QMenu("@@ Developer Mode On @@")
        origin.menubar.addMenu(origin.developerMode)

        # --------------------
        # Asset Database
        # --------------------
        origin.assetDBMenu = QMenu("🗄️DataBase")
        origin.assetDBMenu.addAction("Open Asset Data Base", lambda: self.openDataBase())
        origin.assetDBMenu.addAction("Check Connection", lambda: self.checkConnection())
        origin.menubar.addMenu(origin.assetDBMenu)

        # --------------------
        # Task Database
        # --------------------
        origin.taskMenu = QMenu("📋 tManager")
        origin.taskMenu.addAction("Run Flask (DEVELOPEMENT", lambda: self.openTManager())
        origin.menubar.addMenu(origin.taskMenu)

        # --------------------
        # USD
        # --------------------
        origin.agentMenu = QMenu("📢USD")
        origin.agentMenu.addAction("Show usd Viewer", lambda: self.showUsdPanel())
        origin.agentMenu.addAction("Show Product Dots", lambda: self.activateBeatifulPrism())
        origin.menubar.addMenu(origin.agentMenu)

        # --------------------
        # BACK UP MANAGER
        # --------------------
        origin.backUpMenu = QMenu("💽Backup")
        origin.backUpMenu.addAction("Open Back Up Manager", lambda: self.openBackupManager())
        origin.backUpMenu.addAction("Run incremental backup", lambda: self.openBackupManager())
        origin.backUpMenu.addAction("Run full backup", lambda: self.openBackupManager())
        origin.menubar.addMenu(origin.backUpMenu)

        # --------------------
        # Admin Menu
        # -------------------- 
        currentUser = os.environ["PRISM_USER"]

        # BEATIFUL PRISM
        users = tVars.userSettings

        # Look for exact username or in knownNames
        for user in users:
            user_username = user["username"].lower()

            # Check exact username match
            if currentUser == user_username:
                userRole = user["role"]
                print(f'\n----- Admin Mode On -----\n')
                if userRole == "Admin":
                    origin.adminMenu = QMenu("🔒Admin")
                    origin.adminMenu.addAction("User Configuration", lambda: self.showConfiguration())
                    origin.menubar.addMenu(origin.adminMenu)
                    
    

    # =======================================
    # User
    # =======================================

    def setUser(self, origin):
        """Returns a tuple: (name, abbreviation, role)
        - If the PC username exists in userSettings.json, return that user's info.
        - Otherwise, return a Guest user with generated name and abbreviation."""
        
        pc_username = getpass.getuser().lower()
        username, abrev = "guest", "guest"  # default values

        users = tVars.userSettings

        for user in users: # Look for exact username or in knownNames
            user_username = user["username"].lower()
            known_names = [k.lower() for k in user.get("knownNames", [])]

            if pc_username == user_username: # Check exact username match
                username, abrev, role = user["username"], user["abreviation"], user["role"]
                print("user coincidence detected")
                break
            if pc_username in known_names: # Check knownNames
                username, abrev, role = user["username"], user["abreviation"], user["role"]
                break

        os.environ["PRISM_USER"] = username
        os.environ["PRISM_USER_ABREVIATION"] = abrev

        print(f"username: {username}\n")

        self.core.users.setUser(username, True, abrev, True)
        self.core.username = username
    
    def updateUserData(self, origin):
        print("Updating user settings from userDataBase")
        try:
            self.db_ops.updateLocalUserDataBase()
        except:
            print("Could not update local settings from userdataBase")

    # =======================================
    # Admin
    # =======================================

    def showConfiguration(self):
            print("Show configuration window")
            self.configWindow = ConfigDrivenWindow()
            self.configWindow.show()

    # =======================================
    # Discord
    # =======================================

    def discord_testMessage(self):
        try:
            discord_notifier.testMessage()
            self.core.popup("Message Sent")
        except:
            self.core.popup("Error, Check Code")
    
    # =======================================
    # Asset DataBase
    # =======================================

    def openDataBase(self):
        pass

    # =======================================
    # TManager
    # =======================================

    def openTManager(self):
        env_python = os.path.join((tVars.CUSTOM_ENV), "Scripts", "python.exe")
        tlManager_path = os.path.join((tVars.PROJECT_ROOT), "00_Pipeline", "Plugins", "tlManager")
        script_path = os.path.join(tlManager_path, "app.py" )

        print(env_python)
        print(tlManager_path)
        print(script_path)

        subprocess.Popen([env_python, script_path])


    # =======================================
    # Connection Status
    # =======================================

    def checkConnectionStatus(self, origin):
        self.connectionStatusInstance = connectionStatus.connectionStatus(self.core, self.plugin)
        self.connectionStatusInstance.createStatusIndicator(origin)
        self.connectionStatusInstance.getConnection()
    
    def checkConnection(self):
        if hasattr (self, 'connectionStatusInstance'):
            self.connectionStatusInstance.getConnection()
        else:
            self.core.popup("Connection status not initialized")

    # =======================================
    # Back Up
    # =======================================

    def openBackupManager(self):
        try:
            if self.backUpManager == None:
                self.backUpManager = SafeCopyApp()
            self.backUpManager.show()
        except:
            self.core.popup("Unable to open back up menu manager. Sorry")
            print("Unable to open back up menu manager. Sorry")

    # =======================================
    #  USD Panel
    # =======================================

    def showUsdPanel(self): #show usd panel actualitzat 09/2
        try:
            from Addons.PrismUSDviewer import usdPanel
            self.usdPanel = usdPanel.usdViewerOnPrism(core=self.core)
            self.usdPanel.showUsdPanel()
            # self.usdPanel.showUsdReferences()
        except Exception as e:
            print(f"Unable to show USD panel. Check code. Error: {e}")
            self.core.popup("Unable to show USD panel. Check code")
            pass

    # =======================================
    # Assets
    # =======================================

    def assetAction(self, origin, menu, index):
        self.astActions = assetActions.allAstActions(core=self.core, usdViewer=self.usdPanel)
        self.astActions.assetActionPanel(origin, menu, index)

    def shotCreation(self, origin, menu, index):
        self.shtActions = shotActions.allShotActions(core=self.core, usdViewer=self.usdPanel)
        self.shtActions.shotActionPanel(origin, menu, index)

    def activateBeatifulPrism(self):
        if not self.beatifulP:
            self.beatifulP = bp.beatifulPrism(self.core)

        self.beatifulP._beatifulPrism()


    def productAction(self, origin, menu, index):
        print("Product context menu requested")

    # =======================================
    # EXECUTABLE OVERRIDE
    # =======================================

    def openFile(self, filepath):
        base, ext = os.path.splitext(filepath)

        if ext == ".ma" or ext == ".mb":
            subprocess.Popen([tVars.MAYA_BAT, filepath], env=self.core.startEnv)
        else:
            # call the original openFile function
            self.core.plugins.callUnpatchedFunction(self.core.openFile, filepath)
        



