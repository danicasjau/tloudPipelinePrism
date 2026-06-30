# ///////////////////////////////////////////////////////////////////////////////////////
# userManager - userOperations  - by 2LOUD - dev. Roger Armengol Martí
# ///////////////////////////////////////////////////////////////////////////////////////

import json
import os
from datetime import datetime

# =======================================
# Variables
# =======================================
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

# =======================================
# Functions
# =======================================

def getCurrentUser():
    return os.environ["PRISM_USER"]
    
def getCurrentUserAbrev():
    return os.environ["PRISM_USER_ABREVIATION"]

def getUserName():
    prismUser = os.environ["PRISM_USER"]

    userList_path = tVars.userSettings

    with open(userList_path, 'r') as file:
        USERLIST = json.load(file)

    name = ''

    for user in USERLIST:
        username = user['username'].lower()
        name = user["name"]

        if prismUser == username:
            return name


    