import json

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

import os
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()
from dataBase import dataBaseOperations

pluginPath = tVars.PLUGIN_SETTINGS['plugins']['userManager']

CONFIG_PATH = fr"{pluginPath}\data\userManager_config.json"
file_path = fr"{pluginPath}\userSettings.json"


class ConfigDrivenWindow(QMainWindow):#QWidget):
    def __init__(self, parent=None):
        QMainWindow.__init__(self)
        #super().__init__(parent)

        self.setWindowTitle("Configuration Driven Tool")
        self.resize(1000, 850)
        self.setMinimumSize(800, 750)

        self.pages = {}
        self._load_config()
        self._build_ui()
        #self._checkForUpdates()


    # --------------------------------------------------
    # CONFIG
    # --------------------------------------------------
    def _load_config(self):
        with open(CONFIG_PATH, "r") as f:
            self.config = json.load(f)
    

    # --------------------------------------------------
    # AUTO
    # --------------------------------------------------
    def _checkForUpdates():
        pass


    # --------------------------------------------------
    # UI
    # --------------------------------------------------

    def _build_ui(self):
        # CENTRAL WIDGET (this is the key)
        central = QWidget()
        self.setCentralWidget(central)

        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)

        # LEFT SIDE (CONTENT)
        self.stack = QStackedWidget()

        main_layout.addWidget(self.stack, 1)

        # RIGHT: MENU PANEL
        self.menu_panel = QWidget()
        self.menu_panel.setObjectName("MenuPanel")
        self.menu_panel.setFixedWidth(260)
        self.menu_panel.setAutoFillBackground(True)

        menu_layout = QVBoxLayout(self.menu_panel)
        menu_layout.setAlignment(Qt.AlignTop)

        main_layout.addWidget(self.menu_panel)

        self._build_pages()
        self._build_menus(menu_layout)


    # -----------------------------------------------
    # PAGES
    # --------------------------------------------------

    def _build_pages(self):
        # Dashboard example
        print("Bilding updated pages")
        dashboardWin = GeneralConfigurationWindow()  # general config window setting
        self._register_page("DashboardPage", dashboardWin)

        # User Management (from your provided code)
        user_mgmt = UserManagementWindow()  # must exist in userManagement
        self._register_page("UserManagementPage", user_mgmt)

        assetdash = QLabel("Asset manager")
        assetdash.setAlignment(Qt.AlignCenter)
        self._register_page("AssetManagementPage", assetdash)


    def _register_page(self, name, widget):
        self.pages[name] = widget
        self.stack.addWidget(widget)


    # --------------------------------------------------
    # MENUS
    # --------------------------------------------------
    def _build_menus(self, layout):
        for menu in self.config["menus"]:
            group = QGroupBox(menu["name"])
            group_layout = QVBoxLayout(group)

            for item in menu["items"]:
                btn = QPushButton(item["label"])
                btn.clicked.connect(
                    lambda checked=False, w=item["widget"]:
                    self._show_page(w)
                )
                group_layout.addWidget(btn)

            layout.addWidget(group)

        layout.addStretch()


    # --------------------------------------------------
    # PAGE SWITCH
    # --------------------------------------------------

    def _show_page(self, page_name):
        widget = self.pages.get(page_name)
        if widget:
            self.stack.setCurrentWidget(widget)


class User:
    def __init__(self):
        self.id = None
        self.name = None
        self.username = None
        self.abreviation = None
        self.role = "Artist"
        self.power = 1
        self.gmail = None
        self.discordName = None
        self.discordid = None
        self.departments = None
        self.depts_supervisor = None
        self.depts_lead = None
        self.depts_artist = None
        self.depts_collab = None
        self.knownNames = None


    def _load_users(self):
        if not os.path.exists(file_path):
            return []
        with open(file_path, "r") as f:
            return json.load(f)

    def _save_users(self, users):
        with open(file_path, "w") as f:
            json.dump(users, f, indent=4)

    def setUser(self, id):
        users = self._load_users()
        for user in users:
            if user["id"] == id:
                self.__dict__.update(user)
                return True
        return False

    def saveUser(self):
        users = self._load_users()
        for i, user in enumerate(users):
            if user["id"] == self.id:
                users[i] = self.__dict__
                self._save_users(users)
                return True
        return False

    def addUser(self):
        users = self._load_users()

        if any(u["id"] == self.id for u in users):
            return False

        users.append(self.__dict__)
        self._save_users(users)
        return True


# -------------------------------------------------------------------
# USER MANAGEMENT GUI
# -------------------------------------------------------------------

class UserManagementWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("User Management")
        self.current_user = None

        dataBase_pluginRoot = tVars.PLUGIN_SETTINGS['plugins']['dataBase']
        self.db_operations = dataBaseOperations.operations(dataBase_pluginRoot)

        self._build_ui()
        self._load_user_list()

    # ------------------------------------------------------------
    # UI
    # ------------------------------------------------------------
    def _build_ui(self):
        main_layout = QHBoxLayout(self)

        # ---------------- LEFT : USER LIST ----------------
        left_layout = QVBoxLayout()
        left_layout.addWidget(QLabel("Users"))

        self.user_list = QListWidget()
        self.user_list.currentItemChanged.connect(self._on_user_selected)
        left_layout.addWidget(self.user_list)

        btn_new = QPushButton("New User")
        btn_new.clicked.connect(self._new_user)
        left_layout.addWidget(btn_new)

        main_layout.addLayout(left_layout, 1)

        # ---------------- RIGHT : USER EDIT ----------------
        self.right_layout = QVBoxLayout()
        right_layout = self.right_layout
        right_layout.addWidget(QLabel("User Details"))

        self.e_id = QSpinBox()
        self.e_id.setMaximum(999999)
        right_layout.addLayout(self._row("ID", self.e_id))

        self.e_name = QLineEdit()
        right_layout.addLayout(self._row("Name", self.e_name))

        self.e_prismusername = QLineEdit()
        right_layout.addLayout(self._row("Prism Username", self.e_prismusername))

        self.e_abrev = QLineEdit()
        right_layout.addLayout(self._row("Abbreviation", self.e_abrev))

        self.cb_role = QComboBox()
        self.cb_role.addItems(["Collab", "Artist", "Lead", "Supervisor", "Admin"])
        right_layout.addLayout(self._row("Role", self.cb_role))

        self.sb_power = QSpinBox()
        self.sb_power.setRange(1, 10)
        right_layout.addLayout(self._row("Power", self.sb_power))

        self.e_gmail = QLineEdit()
        right_layout.addLayout(self._row("Contact Mail", self.e_gmail))

        self.e_discordName = QLineEdit()
        right_layout.addLayout(self._row("Discord Name", self.e_discordName))

        self.e_discordid = QLineEdit()
        right_layout.addLayout(self._row("Discord ID", self.e_discordid))

        # DEPARTMENTS
        right_layout.addWidget(QLabel("Departments"))
        dep_selector_row = QHBoxLayout()
        self.cb_department = QComboBox()
        self.cb_department.addItems([
            'Concept Art','Modeling','Texturing','Lookdev','Rigging',
            'Scene Assembly','CFX Creation','MasterLighting','Previz',
            'Layout','Animation','FX','CFX Sim','Lighting','Compositing',
            'RnD', 'Pipeline'
        ])
        self.cb_dept_role = QComboBox()
        self.cb_dept_role.addItems(["Artist", "Lead", "Supervisor", "Collab"])
        bt_department = QPushButton("Add")
        bt_department.setFixedWidth(80)
        bt_department.clicked.connect(self._add_department)
        dep_selector_row.addWidget(self.cb_department)
        dep_selector_row.addWidget(self.cb_dept_role)
        dep_selector_row.addWidget(bt_department)
        right_layout.addLayout(dep_selector_row)

        # Department Displays
        self.e_depts_artist = QPlainTextEdit()
        self.e_depts_lead = QPlainTextEdit()
        self.e_depts_supervisor = QPlainTextEdit()
        self.e_depts_collab = QPlainTextEdit()

        self.e_knownNames = QPlainTextEdit()
        self.e_knownNames.setPlaceholderText("One PC name per line")

        # Allow vertical expansion
        for w in [
            self.e_depts_artist,
            self.e_depts_lead,
            self.e_depts_supervisor,
            self.e_depts_collab,
            self.e_knownNames
        ]:
            w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

        self.row_supervisor = self._row("Supervisor Depts", self.e_depts_supervisor)
        self.row_lead = self._row("Lead Depts", self.e_depts_lead)
        self.row_artist = self._row("Artist Depts", self.e_depts_artist)
        self.row_collab = self._row("Collab Depts", self.e_depts_collab)

        right_layout.addLayout(self.row_supervisor, 1)
        right_layout.addLayout(self.row_lead, 1)
        right_layout.addLayout(self.row_artist, 1)

        # Buttons
        btn_layout = QHBoxLayout()
        btn_save = QPushButton("Save")
        btn_save.clicked.connect(self._save_user)
        btn_layout.addWidget(btn_save)

        right_layout.addLayout(btn_layout)

        main_layout.addLayout(right_layout, 2)

        # NOW connect the signal after all widgets are created
        self.cb_role.currentTextChanged.connect(self._update_role_ui)
        
        # Initialize the UI state
        self._update_role_ui(self.cb_role.currentText())

    def _row(self, label, widget):
        lo = QHBoxLayout()
        lo.addWidget(QLabel(label))
        lo.addWidget(widget)
        return lo

    def _update_role_ui(self, role):
        self.cb_dept_role.clear()

        # Store current index for collab row
        collab_row_index = None
        for i in range(self.right_layout.count()):
            item = self.right_layout.itemAt(i)
            if item and item.layout() == self.row_collab:
                collab_row_index = i
                break

        if role == "Collab":
            # Hide other department rows
            self._set_row_visible(self.row_supervisor, False)
            self._set_row_visible(self.row_lead, False)
            self._set_row_visible(self.row_artist, False)

            # Add collab row if not already in layout
            if collab_row_index is None:
                # Find the index right after the department selector
                insert_index = -1
                for i in range(self.right_layout.count()):
                    item = self.right_layout.itemAt(i)
                    if item and item.layout() == self.row_supervisor:
                        insert_index = i
                        break
                
                if insert_index >= 0:
                    self.right_layout.insertLayout(insert_index, self.row_collab, 1)
            
            self._set_row_visible(self.row_collab, True)
            self.cb_dept_role.addItem("Collab")

        else:
            # Remove collab row from layout completely
            if collab_row_index is not None:
                self.right_layout.takeAt(collab_row_index)
            
            self._set_row_visible(self.row_collab, False)
            
            # Show other department rows
            self._set_row_visible(self.row_supervisor, True)
            self._set_row_visible(self.row_lead, True)
            self._set_row_visible(self.row_artist, True)

            self.cb_dept_role.addItems(["Supervisor", "Lead", "Artist"])

    def _set_row_visible(self, layout, visible):
        for i in range(layout.count()):
            widget = layout.itemAt(i).widget()
            if widget:
                widget.setVisible(visible)

    # ------------------------------------------------------------
    # DATA
    # ------------------------------------------------------------
    def _load_user_list(self):
        self.user_list.clear()
        if not os.path.exists(file_path):
            return

        with open(file_path, "r") as f:
            users = json.load(f)

        for u in users:
            self.user_list.addItem(f'{u["id"]} - {u["name"]}')

    def _on_user_selected(self, item):
        if not item:
            return

        user_id = int(item.text().split(" - ")[0])
        self.current_user = User()
        self.current_user.setUser(user_id)

        self._populate_fields()

    def _add_department(self):
        dep = self.cb_department.currentText()
        role = self.cb_dept_role.currentText()

        role_map = {
            "Artist": self.e_depts_artist,
            "Lead": self.e_depts_lead,
            "Supervisor": self.e_depts_supervisor,
            "Collab": self.e_depts_collab,
        }

        target_widget = role_map.get(role)
        if not target_widget:
            return

        current = [
            line.strip()
            for line in target_widget.toPlainText().splitlines()
            if line.strip()
        ]

        if dep not in current:
            current.append(dep)

        target_widget.setPlainText("\n".join(current))

    def _populate_fields(self):
        u = self.current_user
        self.e_id.setValue(u.id)
        self.e_name.setText(u.name)
        self.e_prismusername.setText(u.username)
        self.e_abrev.setText(u.abreviation)
        self.cb_role.setCurrentText(u.role)
        self.sb_power.setValue(u.power)
        self.e_gmail.setText(u.gmail)
        self.e_discordName.setText(u.discordName)
        self.e_discordid.setText(u.discordid)
        self.e_depts_artist.setPlainText("\n".join(u.depts_artist or []))
        self.e_depts_lead.setPlainText("\n".join(u.depts_lead or []))
        self.e_depts_supervisor.setPlainText("\n".join(u.depts_supervisor or []))
        self.e_depts_collab.setPlainText("\n".join(u.depts_collab or []))
        self.e_knownNames.setPlainText("\n".join(u.knownNames or []))

    def _new_user(self):
        self.current_user = User()

        users = self.current_user._load_users()
        new_id = max([u["id"] for u in users], default=0) + 1
        self.e_id.setValue(new_id)

        self.e_name.clear()
        self.e_prismusername.clear()
        self.e_abrev.clear()
        self.cb_role.setCurrentText("Artist")
        self.sb_power.setValue(1)
        self.e_gmail.setText("")
        self.e_discordName.setText("")
        self.e_discordid.setText("")
        self.e_depts_artist.setPlainText("")
        self.e_depts_lead.setPlainText("")
        self.e_depts_supervisor.setPlainText("")
        self.e_depts_collab.setPlainText("")
        self.e_knownNames.setPlainText("")

    def _save_user(self):
        if not self.current_user:
            return

        self.current_user.id = self.e_id.value()
        self.current_user.name = self.e_name.text()
        self.current_user.username = self.e_prismusername.text()
        self.current_user.abreviation = self.e_abrev.text()
        self.current_user.role = self.cb_role.currentText()
        self.current_user.power = self.sb_power.value()
        self.current_user.gmail = self.e_gmail.text()
        self.current_user.discordName = self.e_discordName.text()
        self.current_user.discordid = self.e_discordid.text()
        self.current_user.depts_artist = [line.strip() for line in self.e_depts_artist.toPlainText().splitlines() if line.strip()]
        self.current_user.depts_lead = [line.strip() for line in self.e_depts_lead.toPlainText().splitlines() if line.strip()]
        self.current_user.depts_supervisor = [line.strip() for line in self.e_depts_supervisor.toPlainText().splitlines() if line.strip()]
        self.current_user.depts_collab = [line.strip() for line in self.e_depts_collab.toPlainText().splitlines() if line.strip()]
        names = [line.strip() for line in self.e_knownNames.toPlainText().splitlines() if line.strip()]
        self.current_user.knownNames = names

        
        # Decide add vs update
        if not self.current_user.saveUser():
            if not self.current_user.addUser():
                QMessageBox.warning(self, "Error", "User ID already exists")
                return

        self._load_user_list()
        self.db_operations.updateOnlineUserDataBase()
        QMessageBox.information(self, "Saved", "User saved successfully")




class GeneralConfigurationWindow(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Managemnt General Configuration 2loud")
        self.current_user = None

        self._build_ui()

    # ------------------------------------------------------------
    # UI
    # ------------------------------------------------------------
    def _build_ui(self):
        main_layout = QHBoxLayout(self)

        self.debug_checkbox = QCheckBox("Debug Mode")
        main_layout.addWidget(self.debug_checkbox)