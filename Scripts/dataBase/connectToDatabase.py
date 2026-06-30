# ///////////////////////////////////////////////////////////////////////////////////////
# DataBase - Connect to Database - by 2LOUD - dev. Roger Armengol Martí
# ///////////////////////////////////////////////////////////////////////////////////////

import os
import sys
import time

# =========================
# Load Custom Libraries
# =========================


from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

# Libs Path
plugin_root = tVars.PLUGIN_SETTINGS["plugins"]["dataBase"]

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


class GoogleSheetsConnection:
    """
    Handles Google Sheets authentication and connection.
    Manages credentials and provides a reusable service object.
    """
    
    # Google Sheets API scopes
    SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
    
    def __init__(self, plugin_root):

        """
        Initialize the Google Sheets connection handler.
        
        Args:
            plugin_root: Root directory of the plugin (usually __file__ from calling script)
        """

        self.plugin_root = plugin_root
        self.creds_path = os.path.join((tVars.PLUGIN_SETTINGS['root']['pipeline']), "Credentials")
        self.creds_file = os.path.join(self.creds_path, "clientCredentials", "clientCredentials.json")
        self.token_file = os.path.join(self.creds_path, "clientCredentials", "token.json")
        self._service = None
        self._creds = None
    
    
    def _get_credentials(self):

        """
        Get or refresh Google OAuth credentials.
        
        Returns:
            Credentials: Valid Google OAuth2 credentials
            
        Raises:
            FileNotFoundError: If credentials file is missing
            Exception: If authentication fails
        """

        if not os.path.exists(self.creds_file):
            raise FileNotFoundError(
                f"Credentials file not found at: {self.creds_file}\n"
                "Please add your Google Cloud credentials file."
            )
        
        creds = None
        
        # Load existing token if available
        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, self.SCOPES)
        
        # Refresh or create new credentials
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                # Refresh expired credentials
                creds.refresh(Request())
            else:
                # Run OAuth flow for new credentials
                flow = InstalledAppFlow.from_client_secrets_file(self.creds_file, self.SCOPES)
                creds = flow.run_local_server(port=0)
            
            # Save credentials for future use
            with open(self.token_file, "w") as token:
                token.write(creds.to_json())
        
        return creds
    
    
    def get_service(self, force_refresh=False):
        """
        Get the Google Sheets API service object.
        
        Args:
            force_refresh: If True, forces credential refresh
            
        Returns:
            Resource: Google Sheets API service object
        """
        if self._service is None or force_refresh:
            self._creds = self._get_credentials()
            self._service = build("sheets", "v4", credentials=self._creds)
        
        return self._service
    
    
    def check_connection(self, spreadsheet_id):
        """
        Verify connection to Google Sheets by attempting to access a spreadsheet.
        
        Args:
            spreadsheet_id: ID of the spreadsheet to test access
            
        Returns:
            bool: True if connection successful
            
        Raises:
            HttpError: If API request fails
            Exception: If connection fails
        """
        print(f"Check Connection started on: {spreadsheet_id}")

        try:
            service = self.get_service()
            # Minimal API call to verify access
            service.spreadsheets().get(spreadsheetId=spreadsheet_id).execute()
            return True
        except HttpError as e:
            raise Exception(f"Failed to connect to Google Sheets: {e}")
        except Exception as e:
            raise Exception(f"Connection error: {e}")
    
    

# Convenience function for backward compatibility
def get_GoogleConnection():
    """
    Get a GoogleSheetsConnection instance.
    Args:
        plugin_root: Root directory of the plugin
    Returns:
        GoogleSheetsConnection: Connection instance
    """
    conectionPort = GoogleSheetsConnection(plugin_root)
    return conectionPort