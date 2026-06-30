# ///////////////////////////////////////////////////////////////////////////////////////
# DataBase - connectionStatus - by 2LOUD - dev. Roger Armengol Martí
# ///////////////////////////////////////////////////////////////////////////////////////

import sys
import os

try:
    from PySide6.QtCore import *   
    from PySide6.QtGui import *
    from PySide6.QtWidgets import *

    from PySide6.QtCore import QThread, Signal

except:
    from qtpy.QtCore import *                   # pyright: ignore[reportMissingImports]
    from qtpy.QtGui import *                    # pyright: ignore[reportMissingImports]
    from qtpy.QtWidgets import *                # pyright: ignore[reportMissingImports]

    from qtpy.QtCore import QThread, Signal     # pyright: ignore[reportMissingImports]




# Custom Imports

from Utils.APIs.discord import discord_notifier
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

sys.path.append(tVars.CUSTOM_ENV_LIBS)

from dataBase import connectToDatabase, dataBaseOperations
from userManager import userOperations



# ========================================================================================================================
# Functions
# ========================================================================================================================

class ConnectionCheckThread(QThread):

    """
    Thread for checking Google Sheets Connection
    """

    finished = Signal(bool, str)

    def __init__(self, connection, spreadsheet_id):
        super().__init__()
        self.connection = connection
        self.spreadsheet_id = spreadsheet_id
    
    def run(self):

        """Runs in background thread"""

        try:
            result = self.connection.check_connection(self.spreadsheet_id)
            self.finished.emit(True, "Connected")

        except Exception as e:
            self.finished.emit(False, str(e))

class connectionStatus(object):
    def __init__(self, core, plugin):
        self.core = core
        self.plugin = plugin

        dataBase_pluginRoot = tVars.PLUGIN_SETTINGS['plugins']['dataBase']
        self.db_ops = dataBaseOperations.operations(dataBase_pluginRoot)
        
        # Variables
        self.connection_status = 0  # Track connection state, 0 = Offline - 1 = Online - 2 = Checking   -   default = ERROR
        self.status_label = None  # Will hold the status widget
        self.status_icon = None  # Will hold the status icon
        self.status_text = None  # Will hold the status text





    def getConnection(self):
        
        """
        Get or create the Google Sheets connection.
        
        Returns:
            GoogleSheetsConnection: Active connection instance
        """

        self.connection_status = 2
        self.updateStatusIndicator()
        

        connectionPort = connectToDatabase.get_GoogleConnection()
        self.connection = connectionPort.check_connection(spreadsheet_id=tVars.spreadsheet_IDs['spreadsheetIDs']['log'])


        if self.connection == True:
            self.connection_status = 1
        else:
            self.connection_status = 0

        self.updateStatusIndicator()

        return self.connection_status
    


    def createStatusIndicator(self, origin):
        
        """
        Creates a status indicator to show the current connection status
        """

        # Create Widget
        status_widget = QWidget()
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(5, 0, 10, 0)
        status_layout.setSpacing(5)
        
        self.title_text = QLabel("2LOUD PRISM ")
        self.title_text.setStyleSheet("color: gray; font-size: 18px;")


        # Create status icon (colored circle)
        self.status_icon = QLabel("●")
        self.status_icon.setStyleSheet("color: gray; font-size: 14px;")
        
        # Create status text
        self.status_text = QLabel("Checking...")
        self.status_text.setStyleSheet("color: gray; font-size: 14px;") # font-weight: bold;
        
        # Add to layout
        status_layout.addWidget(self.title_text)
        status_layout.addWidget(self.status_icon)
        status_layout.addWidget(self.status_text)
        status_widget.setLayout(status_layout)
        
        # Add to menu bar (left side)
        origin.menubar.setCornerWidget(status_widget, Qt.TopLeftCorner)
        #origin.menubar.addWidget(status_widget, Qt.TopRightCorner)
        
        # Store reference
        self.status_label = status_widget
    
    def updateStatusIndicator(self, origin=None):

        """
        Update the status indicator based on connection state.
        """

        if self.status_icon is None or self.status_text is None:
            print("Status indicator not initialized yet")
            return
    
        if not hasattr(self, 'status_icon') or not hasattr(self, 'status_text'):
            return
    
        print(f'current connection_status = {self.connection_status}')    
        
        if self.connection_status == 1: # Online
            self.status_icon.setStyleSheet("color: #00ff00; font-size: 14px;")  # Green
            self.status_text.setStyleSheet("color: #00ff00; font-weight: bold;")
            self.status_text.setText("Online    ")
            self.status_icon.setToolTip("Google Sheets connection active")
            self.status_text.setToolTip("Google Sheets connection active")
            discord_notifier.send_connection_success()
            self.db_ops.log(taskname="connect_to_server", user=userOperations.getUserName(), comment='User connected succesfully to database')
            

        elif self.connection_status == 0: # Offline
            self.status_icon.setStyleSheet("color: #ff4444; font-size: 14px;")  # Red
            self.status_text.setStyleSheet("color: #ff4444; font-weight: bold;")
            self.status_text.setText("Offline   ")
            self.status_icon.setToolTip("Google Sheets connection failed")
            self.status_text.setToolTip("Google Sheets connection failed")
            discord_notifier.send_connection_failure()

        elif self.connection_status == 2: # Checking
            self.status_icon.setStyleSheet("color: #ff9c33; font-size: 14px;")  # Orange
            self.status_text.setStyleSheet("color: #ff9c33; font-weight: bold;")
            self.status_text.setText("Checking...")
            self.status_icon.setToolTip("Connecting to DataBase")
            self.status_text.setToolTip("Connecting to DataBase")