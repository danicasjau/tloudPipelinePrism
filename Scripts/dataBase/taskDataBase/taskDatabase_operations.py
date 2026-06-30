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
from dataBase import dataBaseOperations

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

class task_operations:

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

        self.spreadsheetID = tVars.spreadsheet_IDs['spreadsheetIDs']['taskDatabase']
    
    # ========================================================================================================================
    # Automatic Functions
    # ========================================================================================================================
    
    def get_service(self):
        return self.sheet_connection.get_service()
    
    def generateID(self, department, user, supervisor):
        """
        Generates a new ID for a task -ex: pln-0001-ra-dc

        ARGS:
            self: Description
            department: Description
            user: Description
            supervisor: Description
        """

        departmentNameCorrelation = {
            'pipeline': 'pln',
            

        }


    

    def get_allTaskID(self):

        """
        Reads all task ID
            
        Returns:
            list: 2D list of all task IDs
            
        Raises:
            HttpError: If API request fails
        """

        tasks = self.get_allTasks()

        taskIDs = ""

        try:
            for task in tasks:
                if len(task) > 1:
                    db_assetID = task[1]
                    if db_assetID:
                        taskIDs.add(db_assetID)
            
            return taskIDs
        except Exception as e:
            raise Exception(f"Failed to load all IDs: {e}")


    def get_allTasks(self):
        
        """
        Read all data.
            
        Returns:
            list: 2D list of cell values
            
        Raises:
            HttpError: If API request fails
        """

        try:
            service = self.get_service()
            result = service.spreadsheets().values().get(
                spreadsheetId=self.spreadsheetID,
                range="taskDataBase!A3:ZZ"
            ).execute()
            return result.get('values', [])
        except HttpError as e:
            raise Exception(f"Failed to read from sheet: {e}")


    def write_newTask(self, taskName, taskPriority, taskStatus, taskDepartment, description, reference, user, supervisor, startdate, duedate):
        """
        Write data to a specific range, overwriting existing content.
        
        Args:
            taskName: the name of the task -ex: Development_taskDatabase
            taskPriority: priority of the task -ex: LOW, MEDIUM, HIGH
            taskStatus: the status of the current task -ex: TO DO, DOING, DONE, APPROVED, REVISE, CANCELLED
            taskDepartment: department of the current task -ex: Pipeline, Modeling....
            description: extensive description for the task
            reference: the ID of the shot or asset to work on
            user: the user who has to do the task (userName)
            supervisor: the supervisor of the task (userName)
            startDate: the date to start
            endDate: when it must be done

        Returns:
            dict: API response with update details
            
        Raises:
            HttpError: If API request fails
        """

        try:
            service = self.get_service()
            body = {"values": values}
            
            result = service.spreadsheets().values().update(
                spreadsheetId=self.spreadsheetID,
                range=range_name,
                valueInputOption="RAW",
                body=body
            ).execute()
            
            return result
        except HttpError as e:
            raise Exception(f"Failed to write to sheet: {e}")


    def update_task(self, taskID, updatedInfo):
        pass
