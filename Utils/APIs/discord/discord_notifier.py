# ///////////////////////////////////////////////////////////////////////////////////////
# discord_notifier - Discord webhook integration for pipeline notifications
# by 2LOUD - Sends messages about assets, connections, and pipeline events to Discord
# ///////////////////////////////////////////////////////////////////////////////////////
"""
Functions in file:
- MAIN LOGIC
send_discord_message_normal
getDiscordUser
send_discord_message

- SUB FUNCTIONS
send_connection_success
send_connection_failure
newAsset -> new asset message
testMessage
"""

import json
import urllib.request
import urllib.error
import os
import socket
from datetime import datetime
import threading

# =======================================
# Variables
# =======================================
from Prism_tloudPipeline_Variables import tloudVariables
from userManager import userOperations

tVars = tloudVariables()

# =======================================
# Main Sender
# =======================================

def send_discord_message_normal(discordMessage, embed=True, color=None, title=None, whRequest=None):
    """
    Send a message to Discord webhook.
    
    Args:
        message: The message string to send
        embed: If True, send as a rich embed
        color: Hex color for embed (e.g., 0x00ff00 for green)
        title: Title for the embed
        
    Returns:
        bool: True if successful, False otherwise
    """
    
    try:
        # Create Webhooks
        with open(tVars.discordWebhooks, "r") as configs:
            WEBHOOKS = json.load(configs)

        wh_root = WEBHOOKS["discordWebhooks"]["database"]

        wh_database_connection = wh_root["connection"]
        wh_database_assetLogger = wh_root["assetLogger"]
        wh_database_log = wh_root["log"]
        wh_database_update = wh_root["update"]
        wh_database_backup = wh_root["backup"] # to send messages from back up manager

        # Assign Webhook
        if whRequest == "connection":
            wh = wh_database_connection
        elif whRequest == 'assetLogger':
            wh = wh_database_assetLogger
        elif whRequest == 'update':
            wh =  wh_database_update
        elif whRequest == 'log':
            wh = wh_database_log
        elif whRequest == 'backup':
            wh = wh_database_backup
        else:
            wh = wh_database_log
        
        if embed:
            # Create rich embed
            embed_data = {
                "description": str(discordMessage),
                "color": color or 0x00ff00,  # Default green
                "timestamp": datetime.utcnow().isoformat()
            }
            
            if title:
                embed_data["title"] = title
            
            data = {"embeds": [embed_data]}
        else:
            # Simple text message
            data = {"content": str(discordMessage)}
        
        json_data = json.dumps(data).encode('utf-8')
        
        req = urllib.request.Request(
            wh,
            data=json_data,
            headers={
                'Content-Type': 'application/json',
                'User-Agent': 'PrismPipeline/1.0'
            },
            method='POST'
        )

        with urllib.request.urlopen(req, timeout=10) as response:
            print(f"Discrod message sent correctly: {discordMessage}")
            return True
            
    except urllib.error.HTTPError as e:
        error_body = e.read().decode('utf-8', errors='ignore')
        print(f"Discord webhook HTTP error {e.code}: {e.reason}")
        print(f"Error details: {error_body}")
        return False
    except urllib.error.URLError as e:
        print(f"Discord webhook URL error: {e.reason}")
        return False
    except Exception as e:
        print(f"Discord webhook error: {str(e)}")
        return False

def getDiscordUser(prismUser):
    if not prismUser:
        prismUser = "guest"

    userList_path = tVars.userSettings

    with open(userList_path, 'r') as file:
        USERLIST = json.load(file)

    discordUserID = ''

    for user in USERLIST:
        username = user['username'].lower()
        discordid = user["discordid"]

        if prismUser == username:
            discordUserID = f"<@{discordid}>"

    return discordUserID

def send_discord_message(discordMessage, embed=True, color=None, title=None, whRequest=None):
    print("="*10, "Creating disscord missage async")
    thread = threading.Thread(
        target=send_discord_message_normal,
        args=(discordMessage, embed, color, title, whRequest),
        daemon=True  # Allows program to exit without waiting for thread
    )
    thread.start()
    return thread

# =======================================
# Sub Types
# =======================================

def send_connection_success(xtraMessage=None):
    """
    Send a connection success message with username and machine name.
    Returns:
        bool: True if successful, False otherwise
    """

    if xtraMessage == None:
            xtraMessage = ""

    try:
        # Get username from environment
        username = os.getenv("USERNAME") or os.getenv("USER") or "Unknown User"
        
        # Get machine name
        machine_name = socket.gethostname()
        
        # Create the message
        prismUser = userOperations.getCurrentUser()
        discordUser = getDiscordUser(prismUser)
        discordMessage = f"{discordUser} connected as **{username}** using **{machine_name}**\n{xtraMessage}"
        
        return send_discord_message(discordMessage,embed=True,color=0x00ff00,title="✅ Database Connection", whRequest="connection")
        
    except Exception as e:
        print(f"Error creating connection message: {str(e)}")
        return False

def send_connection_failure(xtraMessage=None):
    """
    Send a connection failure message with username and machine name.
    
    Returns:
        bool: True if fail, False otherwise
    """

    if xtraMessage == None:
        xtraMessage = ""

    try:
        # Get username from environment
        username = os.getenv("USERNAME") or os.getenv("USER") or "Unknown User"
        # Get machine name
        machine_name = socket.gethostname()
        # Create the message
        discordMessage = f"**{username}** could not conenct using **{machine_name}**\n{xtraMessage}"

        return send_discord_message(discordMessage,embed=True,color=0xFF0000,title="❌ Database Connection", whRequest="connection")
        
    except Exception as e:
        print(f"Error creating connection message: {str(e)}")
        return False

def newAsset(assetName, asset_metadata, prismUser):
    print('\n ----- Preparing Discord Message -----')

    data = asset_metadata

    asset_name = data['asset_name']['value']
    id = data['id']['value']
    description = data['description']['value']
    asset_type = data['asset_type']['value']
    min_cam_distance = data['min_cam_distance']['value']
    path = data['path']['value']
    date_created = data['date_created']['value']
    last_update = data['last_update']['value']
    geo_variants = data['geo_variants']['value']
    geo_names_list = data['geo_names']['value']

    textures_size = data['texture_size']['value']
    mtl_variants = data['mtl_variants']['value']
    mtl_names_list = data['mtl_names']['value']

    discordUser = getDiscordUser(prismUser)

    discordMessage = f"""
    {discordUser}
    ----- Asset Info -----
    Asset Name: {asset_name}
    Id: {id}
    Description: {description}
    Asset Type: {asset_type}
    Min Cam Distance: {min_cam_distance}
    Path: {path}
    Date Created: {date_created}
    Last Update: {last_update}

    ----- Geometry -----
    Geo Variants: {geo_variants}
    Geo Names: {geo_names_list}

    ----- Material -----
    Textures Size: {textures_size}
    Mtl Variants: {mtl_variants}
    Mtl Names: {mtl_names_list}

    """

    print(f'\nDiscrod Message:\n{discordMessage}')
    send_discord_message(discordMessage, embed=True, color=0x6757b7, title="☑️ New Asset Created", whRequest="assetLogger")

def testMessage():
    """
    Docstring for testMessage, send a test message to discord logs channel
    """
    discordMessage = "Test message"
    send_discord_message(discordMessage, embed=True, color=0xb0b0b0, title="🧪 Test Message", whRequest="log")