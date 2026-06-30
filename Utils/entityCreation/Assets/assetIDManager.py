# ///////////////////////////////////////////////////////////////////////////////////////
# assetIDManager - Asset ID and database management for asset creation workflow
# by 2LOUD - Manages asset ID generation, database operations, and asset metadata
# ///////////////////////////////////////////////////////////////////////////////////////


import sys
import os
import json
from typing import Dict

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

from dataBase import dataBaseOperations


# ========================================================================================================================
# Functions
# ========================================================================================================================


class IDManager:
    def __init__(self):
        self.assetInf_path = os.path.join((tVars.PLUGIN_SETTINGS["root"]["pipeline"]),"Assetinfo","assetInfo.json")

        dataBase_pluginRoot = tVars.PLUGIN_SETTINGS['plugins']['dataBase']
        self.db_ops = dataBaseOperations.operations(dataBase_pluginRoot)

        self.ASSET_INF = self._load_assetInfo()
        self.ASSET_DB = self._load_assetDataBase()



    # -------------------------
    # Fetch Data
    # -------------------------
    
    def _load_assetDataBase(self):
        try:
            spreadsheet = tVars.spreadsheet_IDs['spreadsheetIDs']['assetDatabase']
            dataBase_DATA = self.db_ops.read_range(spreadsheet_id=spreadsheet, range_name="assetDataBase!A3:ZZ")
            return dataBase_DATA
        except Exception as e:
            raise RuntimeError(f"Could not load asset info from dataBase") from e

    def _load_assetInfo(self):
        try:
            with open (self.assetInf_path, "r") as jsonfile:
                assetInfo_DATA = json.load(jsonfile)
                return assetInfo_DATA
        except Exception as e:
            raise RuntimeError(f"Could not load asset info from {self.assetInf_path}") from e
    
    def refresh_data(self):
        """Reload asset data from both database and JSON file"""
        self.ASSET_INF = self._load_assetInfo()
        self.ASSET_DB = self._load_assetDataBase()
            
        
    # -------------------------
    # ID Ops
    # -------------------------

    def get_allExisting_IDs(self):
        IDs = set() # empty list


        for db_assetData in self.ASSET_DB:
            if len(db_assetData) > 1:
                db_assetID = db_assetData[1]
                if db_assetID:
                    IDs.add(db_assetID)
    

        astInf_assets = self.ASSET_INF.get("assets", {})

        for astInf_assetData in astInf_assets.values():

            astInf_assetID = (astInf_assetData.get('metadata', {}).get('ID', {}).get('value'))

            if astInf_assetID:
                IDs.add(astInf_assetID)

        print(f"All IDs: {IDs}")
        return IDs




    def generate_id(self, assetType):
        """
        Generate an ID for the asset
        Example: S001XX, D052XX, E001XX, C015XX --> S-001-X-X
        Criteria: <TYPE><numericIdentifyer_3digits><X-reserved><X-reserved>

        Args:
            assetName: the name of the asset
            assetType: wheather the asset is a S-Asset Static D-Asset Dynamic E-Environment C-Character
        
        Returns:
            string: returns the ID
        
        Raises:
            Exception: if it could connect to database or else

        """

        if not assetType:
            raise ValueError("assetType is required (S, D, E, C)")

        assetType = assetType.upper()

        existingIDs = self.get_allExisting_IDs()

        # Filter IDs by asset type
        type_ids = [
            i for i in existingIDs
            if i.startswith(assetType) and len(i) >= 4 and i[1:4].isdigit()
        ]

        # Extract numeric part
        numbers = [int(i[1:4]) for i in type_ids]

        # Get next number
        next_number = max(numbers) + 1 if numbers else 1

        # Build ID
        new_id = f"{assetType}{next_number:03d}XX"

        return new_id