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


import os
import json
import sys
import tempfile
from pathlib import Path

# developer mode tloudPipeline

class Prism_tloudPipeline_Variables(object):
    def __init__(self, core, plugin):
        self.version = "v2.0.0"
        self.pluginName = "tloudPipeline"
        self.pluginType = "Custom"
        self.platforms = ["Windows"]
        self.pluginDirectory = os.path.abspath(os.path.dirname(os.path.dirname(__file__)))

class tloudVariables(object):
    def __init__(self):
        self.PROJECT_ROOT = r'P:\VFX_Project_30\2LOUD\Spotlight'#r'P:\VFX_Project_30\2LOUD\Spotlight'
        self.PLUGIN_NAME = "tloudPipeline"

        self.PLUGIN_ROOT = os.path.join(self.PROJECT_ROOT, '00_Pipeline', 'Plugins', self.PLUGIN_NAME)

        # Appending plugin root
        sys.path.append(self.PLUGIN_ROOT)

        self.SENSITIVE_FOLDER = fr"{self.PLUGIN_ROOT}/data/sensitive/credentials"
        self.SETTINGS_FOLDER = fr"{self.PLUGIN_ROOT}/configuration"

        self.assetInfoPath = os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Assetinfo")
        self.shotInfoPath = os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Shotinfo")

        # Sets general project root files
        self.PLUGIN_SETTINGS = json.load(open(os.path.join(self.SETTINGS_FOLDER, "settings.json")))

        self.TEMP_DIR = Path(tempfile.gettempdir()).resolve() #os.path.join(self.PROJECT_ROOT, "00_Pipeline", "temp")


        self.CUSTOM_ENV = os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Enviroment", "env")
        self.CUSTOM_ENV_LIBS = os.path.join(self.CUSTOM_ENV, "Lib", "site-packages")
        self.USD_ROOT = self.PLUGIN_SETTINGS.get("usd_install_path", "")

        houdini_path = os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Plugins", self.PLUGIN_NAME, "Scripts\studioPrograms\Programs\HOUDINI\nodes")
        os.environ["HOUDINI_OTLSCAN_PATH"] = f"{houdini_path};&"

        databaseFolderName = "dbCredentials"
        self.spreadsheet_IDs = json.load(open(os.path.join(self.SENSITIVE_FOLDER, databaseFolderName, "dataBase_configs.json")))
        self.assetInf = json.load(open(os.path.join(self.SENSITIVE_FOLDER, databaseFolderName, "dataBase_configs.json")))

        discrodFolderName = "discordCredentials"
        self.discordWebhooks = json.load(open(os.path.join(self.SENSITIVE_FOLDER, discrodFolderName, "discord_configurations.json")))

        self.placeHolderUsd = fr"{self.PLUGIN_ROOT}/data/sensitive/placeholder/geometry.usdc"
        self.placeHolderMaterial = fr"{self.PLUGIN_ROOT}/data/sensitive/placeholder/material.usda"

        # SET USER SETTINGS
        self.userSettings = json.load(open(os.path.join(self.SENSITIVE_FOLDER, "userSettings.json")))

        # ----------- MAIN PATHS
        self.ASSETS_PATH = os.path.join(self.PROJECT_ROOT, "03_Production", "Assets")
        self.SHOTS_PATH = os.path.join(self.PROJECT_ROOT, "03_Production", "Shots")

        # ========== SOFTWARE INSTALLATION PATHS (read from settings.json with fallbacks)
        software_paths = self.PLUGIN_SETTINGS.get("software_paths", {})
        
        self.PRISM_ROOT = software_paths.get("prism_root", r"C:\Program Files\Prism2")
        self.PRISM_PYSIDE_PATH = software_paths.get("prism_pyside", r"C:\Program Files\Prism2\PythonLibs\Python3\PySide")
        
        self.HOUDINI_BIN = software_paths.get("houdini_bin", r"C:\Program Files\Side Effects Software\Houdini 21.0.440\bin")
        self.HOUDINI_HYTHON = os.path.join(self.HOUDINI_BIN, "hython.exe")
        
        self.MAYA_BIN = software_paths.get("maya_bin", r"C:\Program Files\Autodesk\Maya2026\bin")
        self.MAYA_BAT = software_paths.get("maya_batch", os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Plugins", self.PLUGIN_NAME, "programs", "MAYA2026", "MAYA2026.bat"))
        
        self.NUKE_PATH = software_paths.get("nuke_path", r"C:\Program Files\Nuke15.2v6")
        
        # Styles and Resources
        self.STYLES_PATH = software_paths.get("styles_path", os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Styles", "loudStyle"))
        
        # Script paths for publishing and importing
        self.VARIANTS_SCRIPT = self.PLUGIN_SETTINGS.get("exportscripts", {}).get("houdinivariants", 
                                                          os.path.join(self.PLUGIN_ROOT, "Scripts", "mayaUsd", "variants.py"))
        self.MAYA_SCRIPTS_PATH = os.path.join(self.PROJECT_ROOT, "00_Pipeline", "Plugins", self.PLUGIN_NAME, "programs", "MAYA2026", "scripts")

        # GENERAL CONFIGURAITON VARIABLES

        self.debugMode = True
        self.banner = """
        Welcome to tloud Prism by 2loudPipline plugin v2.01 studio team.

        ---------------------------------------------------------------------------
         _____   _____       ___   _____  _____  ______                            
        / ___ `.|_   _|    .'   `.|_   _||_   _||_   _ `.                          
        |_/___) |  | |     /  .-.  \ | |    | |    | | `. \                         
        .'____.'  | |   _ | |   | | | '    ' |    | |  | |                         
        / /_____  _| |__/ |\  `-'  /  \ \__/ /    _| |_.' /                         
        |_______||________| `.___.'    `.__.'    |______.'                          
        _______  _____  _______  ________  _____     _____  ____  _____  ________  
        |_   __ \|_   _||_   __ \|_   __  ||_   _|   |_   _||_   \|_   _||_   __  | 
          | |__) | | |    | |__) | | |_ \_|  | |       | |    |   \ | |    | |_ \_| 
          |  ___/  | |    |  ___/  |  _| _   | |   _   | |    | |\ \| |    |  _| _  
        _| |_    _| |_  _| |_    _| |__/ | _| |__/ | _| |_  _| |_\   |_  _| |__/ | 
        |_____|  |_____||_____|  |________||________||_____||_____|\____||________| 

        ----------------------------------------------------------------------------
        . > , > . < , < . > , > . < , < . > , > . < , < . > , < , > . < , < . > , < .

        """
