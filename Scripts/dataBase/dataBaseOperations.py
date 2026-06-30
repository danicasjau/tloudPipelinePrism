# ///////////////////////////////////////////////////////////////////////////////////////
# DataBase - Data Base Operations - by 2LOUD - dev. Roger Armengol Martí
# ///////////////////////////////////////////////////////////////////////////////////////

import os
import sys
import json

from datetime import datetime

# =========================
# Load Custom Libraries
# =========================

# Custom
from Utils.APIs.discord import discord_notifier
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()
from dataBase import connectToDatabase
from userManager import userOperations

sys.path.append(tVars.CUSTOM_ENV_LIBS)

# Import
from google.auth.transport.requests import Request         # pyright: ignore[reportMissingImports]
from google.oauth2.credentials import Credentials          # pyright: ignore[reportMissingImports]
from google_auth_oauthlib.flow import InstalledAppFlow     # pyright: ignore[reportMissingImports]
from googleapiclient.discovery import build                # type: ignore
from googleapiclient.errors import HttpError               # pyright: ignore[reportMissingImports]






# ========================================================================================================================
# Functions
# ========================================================================================================================


class operations:

    """
    Handles Google Sheets operations.
    """
    
    # Google Sheets API scopes
    SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
    
    def __init__(self, plugin_root):

        """
        Initialize the Google Sheets operations.
        """

        self.plugin_root = plugin_root

        self.sheet_connection = connectToDatabase.GoogleSheetsConnection(plugin_root)




    # ========================================================================================================================
    # Automatic Functions
    # ========================================================================================================================
    
    def get_service(self):
        return self.sheet_connection.get_service()


    def read_range(self, spreadsheet_id, range_name):
            
            """
            Read data from a specific range in a spreadsheet.
            
            Args:
                spreadsheet_id: ID of the spreadsheet
                range_name: A1 notation range (e.g., "Sheet1!A1:D10")
                
            Returns:
                list: 2D list of cell values
                
            Raises:
                HttpError: If API request fails
            """

            try:
                service = self.get_service()
                result = service.spreadsheets().values().get(
                    spreadsheetId=spreadsheet_id,
                    range=range_name
                ).execute()
                return result.get('values', [])
            except HttpError as e:
                raise Exception(f"Failed to read from sheet: {e}")
        
            
    def append_row(self, spreadsheet_id, range_name, values):
        """
        Append a row of data to a spreadsheet.
        
        Args:
            spreadsheet_id: ID of the spreadsheet
            range_name: A1 notation range (e.g., "Sheet1!A:A")
            values: List of values to append (will be added as a single row)
            
        Returns:
            dict: API response with update details
            
        Raises:
            HttpError: If API request fails
        """
        try:
            service = self.get_service()
            body = {"values": [values] if isinstance(values[0], str) or not hasattr(values[0], '__iter__') else values}
            
            result = service.spreadsheets().values().append(
                spreadsheetId=spreadsheet_id,
                range=range_name,
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body=body
            ).execute()
            
            return result
        except HttpError as e:
            raise Exception(f"Failed to append to sheet: {e}")


    def write_range(self, spreadsheet_id, range_name, values):
        """
        Write data to a specific range, overwriting existing content.
        
        Args:
            spreadsheet_id: ID of the spreadsheet
            range_name: A1 notation range (e.g., "Sheet1!A1:D10")
            values: 2D list of values to write
            
        Returns:
            dict: API response with update details
            
        Raises:
            HttpError: If API request fails
        """
        try:
            service = self.get_service()
            body = {"values": values}
            
            result = service.spreadsheets().values().update(
                spreadsheetId=spreadsheet_id,
                range=range_name,
                valueInputOption="RAW",
                body=body
            ).execute()
            
            return result
        except HttpError as e:
            raise Exception(f"Failed to write to sheet: {e}")


    def batch_update(self, spreadsheet_id, data_list):
        """
        Perform multiple updates in a single API call.
        
        Args:
            spreadsheet_id: ID of the spreadsheet
            data_list: List of dicts with 'range' and 'values' keys
                    Example: [
                        {'range': 'Sheet1!A1', 'values': [['Value']]},
                        {'range': 'Sheet1!B1', 'values': [['Value2']]}
                    ]
            
        Returns:
            dict: API response with update details
            
        Raises:
            HttpError: If API request fails
        """
        try:
            service = self.get_service()
            body = {
                'valueInputOption': 'RAW',
                'data': data_list
            }
            
            result = service.spreadsheets().values().batchUpdate(
                spreadsheetId=spreadsheet_id,
                body=body
            ).execute()
            
            return result
        except HttpError as e:
            raise Exception(f"Failed to batch update sheet: {e}")




    # ========================================================================================================================
    # Functions
    # ========================================================================================================================

    def log(self, taskname=None, user=None, comment=None):

        # Set Up
        spreadsheetID = tVars.spreadsheet_IDs['spreadsheetIDs']['log']

        # Read Existing Log
        existingLogs = self.read_range(spreadsheetID, 'main_log!B:B')

        # Get Last ID
        ids = []
        for row in existingLogs[1:]:  # skip the first row (header)
            if row and row[0].isdigit():  # only process numeric IDs
                ids.append(int(row[0]))

        # Get the last ID
        last_id = max(ids) if ids else 0

        logID = last_id + 1
                

        from datetime import datetime
        currentTime = datetime.utcnow().isoformat()

        row_data = [taskname, logID, user, currentTime, comment]

        self.append_row(spreadsheetID, 'main_log!A:Z', row_data)


    def build_sheet_data(self, asset_metadata, sheetOrder_json):
        """
        Returns a Google-Sheets-ready row ordered by column letter (A–Z)
        
        Args:
            asset_metadata: Dict with structure {'field': {'value': ..., 'show': ...}}
            sheetOrder_json: Dict mapping field names to column letters
        
        Returns:
            list: Single row ready for Google Sheets (2D format [[value1, value2, ...]])
            the full metadata
        """
        
        # Flatten the JSON structure to get field_name -> column_letter mapping
        field_to_column = {}
        for category in sheetOrder_json.values():
            field_to_column.update(category)
        
        # Sort by column letter (A, B, C, ...)
        ordered_fields = sorted(
            field_to_column.items(),
            key=lambda x: x[1]  # sort by column letter
        )
        
        # Build the row
        row = []
        for field_name, column_letter in ordered_fields:
            # Check if this field exists in asset_metadata
            if field_name in asset_metadata:
                value = asset_metadata[field_name].get("value", "")
                
                # Convert lists to comma-separated string
                if isinstance(value, list):
                    value = ", ".join(map(str, value))
                
                # Convert boolean to string
                elif isinstance(value, bool):
                    value = str(value)
                
                row.append(value)
            else:
                # Field not present in metadata, append empty string
                row.append("")
        
        # Return as 2D list (single row) for Google Sheets API
        return [row], asset_metadata


    def updateAsset(self, asset_name=None, new=False, asset_metadata=None, operationUser=None):

        """
        Update or create an asset in Google Sheets.
        
        Args:
            asset_name: Name of the asset
            new: Whether this is a new asset
            asset_metadata: Dict with structure {'field': {'value': ..., 'show': ...}}
                            Field names should match dataBase_cells.json structure
        """

        # =========================
        # Prepare Data
        # =========================
        
        # Name
        asset_name = asset_name.split("\\")[-1]

        # Date
        from datetime import datetime
        currentTime = datetime.utcnow().isoformat()

        # Load sheet order configuration
        sheetOrder_path = os.path.join(os.path.dirname(__file__), "dataBase_cells.json")
        sheetOrder_json = json.load(open(os.path.join(sheetOrder_path)))
        
        # Add asset name
        asset_metadata['asset_name'] = {'value': asset_name, 'show': True}

        # Add timestamps
        if new:
            asset_metadata['date_created'] = {'value': currentTime, 'show': True}
        
        asset_metadata['last_update'] = {'value': currentTime, 'show': True}

        # Add Description
        try:
            tVars.assetInf
            assetInf_description = tVars.assetInf[f'{asset_name}']['description']
            asset_metadata['description'] = {'value': assetInf_description, 'show': True}
        except:
            asset_metadata['description'] = {'value': '', 'show': True}
        
        # Build the row data
        row_data, metadata = self.build_sheet_data(asset_metadata, sheetOrder_json)


        # Print All Info
        print("\n\n\n----- Starting Data Send To Asset Database -----")
        print(f"\nAsset Name: {asset_name}\n\nAsset Metadata: {asset_metadata}\n\nNew: {new}\n\n")
        print("")
        print("Asset Values (ready for Google Sheets):")
        print(row_data)
        print('')
        print("Asset Values (metadata):")
        print(metadata)

        

        # =========================
        # Write to Google Sheets
        # =========================

        spreadsheetID = tVars.spreadsheet_IDs["spreadsheetIDs"]["assetDatabase"]
        
        if new:
            # Append new row
            self.append_row(spreadsheetID, 'assetDataBase!A:Z', row_data[0])
        else:
            # Update existing row (you'll need logic to find which row)
            # For now, writing to A4 as in your original code
            self.write_range(spreadsheetID, 'assetDataBase!A4', row_data)





        # =========================
        # Discord Notification
        # =========================
        
        # Send Discord notification
        user = userOperations.getCurrentUser()
        discord_notifier.newAsset(asset_name, asset_metadata, user)

        # Print Sucessfull    
        print(f"\nAsset '{asset_name}' {'created' if new else 'updated'} successfully!")
    

    def updateOnlineUserDataBase(self):
        """
        Sync user data from userSettings.json to Google Sheets.
        """

        print("\n\n\n----- Starting User Database Sync -----")

        userList_path = os.path.join(
            tVars.PLUGIN_SETTINGS['plugins']['userManager'],
            "userSettings.json"
        )

        with open(userList_path, 'r') as file:
            users = json.load(file)

        print(f"Loaded {len(users)} users from JSON file")

        rows = []

        for user in users:

            def format_depts(dept_list):
                if dept_list:
                    return "-".join(dept_list).lower().replace(" ", "")
                return ""

            def format_known(names):
                if names:
                    return "-".join(names)
                return ""
            
            def format_fullName(name):
                sepName = name.split('.')
                fullName = sepName[0].title() + " " + sepName[-1].title()
                if sepName[0] == sepName[-1]:
                    fullName = sepName[0].title()

                return fullName

            row = [
                user.get('name', ''),                              # A - user_name
                user.get('id', ''),                                # B - id
                user.get('username', ''),                          # C
                user.get('abreviation', ''),                       # D
                user.get('role', 'Artist'),                        # E
                user.get('power', 1),                              # F
                format_depts(user.get('depts_supervisor', [])),    # G
                format_depts(user.get('depts_lead', [])),          # H
                format_depts(user.get('depts_artist', [])),        # I
                format_depts(user.get('depts_collab', [])),        # J
                format_fullName(user.get('name', '')),             # K - full name
                user.get('gmail', ''),                             # L
                user.get('discordName', ''),                       # M
                user.get('discordid', ''),                         # N
                format_known(user.get('knownNames', [])),          # O
                'TRUE' if user.get('id', 0) < 17 else 'FALSE'      # P
            ]

            rows.append(row)

        spreadsheetID = tVars.spreadsheet_IDs["spreadsheetIDs"]["userDatabase"]

        start_row = 3
        end_row = start_row + len(rows) - 1
        range_name = f"userDataBase!A{start_row}:P{end_row}"

        print(f"Range: {range_name}")
        print(f"Number of rows: {len(rows)}")

        try:
            result = self.write_range(spreadsheetID, range_name, rows)

            print(f"\n✓ Successfully updated {len(rows)} users in Google Sheets")
            print(f"Updated cells: {result.get('updatedCells', 0)}")

            return True

        except Exception as e:
            print(f"\nError updating user database: {e}")
            return False


    def updateLocalUserDataBase(self):
        """
        Sync user data from Google Sheets to userSettings.json.
        """

        print("\n\n\n----- Starting Local User Database Sync -----")

        spreadsheetID = tVars.spreadsheet_IDs["spreadsheetIDs"]["userDatabase"]

        start_row = 3
        range_name = f"userDataBase!A{start_row}:P"

        try:
            onlineDataBase = self.read_range(spreadsheetID, range_name)

            if not onlineDataBase:
                print("No data found in Google Sheets.")
                return False

            print(f"Loaded {len(onlineDataBase)} users from Google Sheets")

        except Exception as e:
            print(f"Error reading from Google Sheets: {e}")
            return False

        users = []

        for row in onlineDataBase:

            while len(row) < 16:
                row.append("")

            (
                user_name,
                user_id,
                username,
                abbreviation,
                role,
                power,
                depts_supervisor,
                depts_lead,
                depts_artist,
                depts_collab,
                full_name,
                gmail,
                discordName,
                discordid,
                knownNames,
                isTloud
            ) = row

            def parse_depts(value):
                if value:
                    return [d.strip() for d in value.split("-") if d.strip()]
                return []

            def parse_known(value):
                if value:
                    return [n.strip() for n in value.split("-") if n.strip()]
                return []

            user = {
                "name": user_name,
                "id": int(user_id) if str(user_id).isdigit() else 0,
                "username": username,
                "abreviation": abbreviation,
                "role": role if role else "Artist",
                "power": int(power) if str(power).isdigit() else 1,
                "depts_supervisor": parse_depts(depts_supervisor),
                "depts_lead": parse_depts(depts_lead),
                "depts_artist": parse_depts(depts_artist),
                "depts_collab": parse_depts(depts_collab),
                "gmail": gmail,
                "discordName": discordName,
                "discordid": discordid,
                "knownNames": parse_known(knownNames)
            }

            users.append(user)

        userList_path = os.path.join(
            tVars.PLUGIN_SETTINGS['plugins']['userManager'],
            "userSettings.json"
        )

        try:
            with open(userList_path, 'w') as file:
                json.dump(users, file, indent=4)

            print(f"\n✓ Successfully updated local database with {len(users)} users")

            return True

        except Exception as e:
            print(f"\nError writing local database: {e}")
            return False

                            
                    
            