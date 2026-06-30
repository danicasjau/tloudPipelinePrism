# ///////////////////////////////////////////////////////////////////////////////////////
# usdAsset_dialog - Asset creation dialog for Prism project browser
# by 2LOUD - Handles asset metadata, USD generation, and database integration
# ///////////////////////////////////////////////////////////////////////////////////////

import os
import sys
from pathlib import Path

try:
    from PySide6.QtCore import *   
    from PySide6.QtGui import *
    from PySide6.QtWidgets import *
    from PySide6.QtCore import QThread, Signal
except:
    from qtpy.QtCore import *   
    from qtpy.QtGui import *
    from qtpy.QtWidgets import *
    from qtpy.QtCore import QThread, Signal

from PrismUtils import PrismWidgets # pyright: ignore[reportMissingImports]
from PrismUtils.Decorators import err_catcher # pyright: ignore[reportMissingImports]


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_BASE_SCRIPTS = PROJECT_ROOT / "dataBase" / "Scripts"
if str(DATA_BASE_SCRIPTS) not in sys.path:
    print(f"{DATA_BASE_SCRIPTS} not found")

from dataBase import dataBaseOperations # pyright: ignore[reportMissingImports]
from discord import discord_notifier
from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()
from userManager import userOperations
from astCreation import assetIDManager


DEPARTMENTS = ["Default", "All"]
USD_PRODUCTS = ["Default", "All"]
ASSET_TYPES = ["Static Asset", "Dynamic Asset", "Character", "Environment"]

CUSTOM_ASSET_BASIC_USD = """#usda 1.0
(
    endTimeCode = 1
    framesPerSecond = 24
    metersPerUnit = 1
    startTimeCode = 1
    timeCodesPerSecond = 24
    upAxis = "Y"
)

def Xform "[ASSETNAME]" (
    kind = "component"
    prepend references = [
        @../../binding/master/[ASSETNAME]_binding_master.usda@</[ASSETNAME]>,
        @../../geometry/master/[ASSETNAME]_geometry_master.usdc@</[ASSETNAME]>
    ]
)
{
    def Xform "geo"
    {
    }

    def Scope "mtl" (
        prepend references = @../../materials/master/[ASSETNAME]_materials_master.usdc@</materials>
    )
    {
    }
}
"""

CUSTOM_ASSET_ENVIORMENT_USD = """#usda 1.0
(
    endTimeCode = 1
    framesPerSecond = 24
    metersPerUnit = 1
    startTimeCode = 1
    timeCodesPerSecond = 24
    upAxis = "Y"
)

def Xform "[ASSETNAME]" (
    kind = "component"
)
{
}
"""

CUSTOM_BINDING_BASIC_USD = """#usda 1.0
(
    endTimeCode = 1
    framesPerSecond = 24
    metersPerUnit = 1
    startTimeCode = 1
    timeCodesPerSecond = 24
    upAxis = "Y"
)

def Scope "[ASSETNAME]" (
    kind = "component"
)
{
    def Xform "geo" (
        prepend apiSchemas = ["MaterialBindingAPI"]
    )
    {
        rel material:binding = </[ASSETNAME]/mtl/[ASSETNAME]_MTL>
    }

    def Scope "mtl" (
        prepend references = @../../materials/master/[ASSETNAME]_materials_master.usdc@</materials>
    )
    {
    }
}
"""


class CreateAssetCustomDlg(PrismWidgets.CreateItem):
    def __init__(self, core, parent=None, startText=None, path=None):
        startText = startText or ""
        super(CreateAssetCustomDlg, self).__init__(
            startText=startText.lstrip("/"), 
            core=core, 
            mode="assetHierarchy", 
            allowChars=["/"]
        )
        self.parentDlg = parent
        self.core = core
        self.thumbXres = 250
        self.thumbYres = 141
        self.imgPath = ""
        self.pmap = None
        self.path = path

        self.assetPath = tVars.ASSETS_PATH

        dataBase_pluginRoot = tVars.PLUGIN_SETTINGS['plugins']['dataBase']
        self.db_ops = dataBaseOperations.operations(dataBase_pluginRoot)
        self.id_manager = assetIDManager.IDManager()

        self.setupUi_()

    @err_catcher(name=__name__)
    def setupUi_(self):
        self.setWindowTitle("Create 2loud custom Asset...")
        self.core.parentWindow(self, parent=self.parentDlg)

        # Setup button icons
        iconPath = os.path.join(
            self.core.prismRoot, "Scripts", "UserInterfacesPrism", "create.png"
        )
        iconC = self.core.media.getColoredIcon(iconPath)
        self.buttonBox.buttons()[0].setIcon(iconC)
        self.buttonBox.buttons()[0].hide()

        iconPath = os.path.join(
            self.core.prismRoot, "Scripts", "UserInterfacesPrism", "delete.png"
        )
        icon = self.core.media.getColoredIcon(iconPath)
        self.buttonBox.buttons()[2].setIcon(icon)

        # Configure item input
        self.w_item.setContentsMargins(0, 0, 0, 0)
        self.e_item.setToolTip("Asset name or comma separated list of asset names.\nParent folders can be included using slashes.")
        self.l_item.setText("Asset(s):")
        
        if (len(self.removePath()) <= 0): 
            pathAddText = ""
        else: 
            pathAddText = self.removePath() + "/"
        self.e_item.setText(pathAddText)

        # Layout margins
        self.layout().setContentsMargins(20, 20, 20, 20)

        # =======================================
        # Logo and Title Section
        # =======================================
        self.logoLabel = QLabel(self)
        self.logoLabel.setFixedSize(50, 50)
        self.logoLabel.setScaledContents(True)

        self.w_logoContainer = QWidget()
        lo_logo = QHBoxLayout(self.w_logoContainer)
        lo_logo.setContentsMargins(10, 10, 10, 10)
        lo_logo.addWidget(self.logoLabel, alignment=Qt.AlignCenter)

        self.layout().insertWidget(0, self.w_logoContainer, alignment=Qt.AlignHCenter)

        self.titleLabel = QLabel("2Loud Asset Creator", self)
        self.titleLabel.setAlignment(Qt.AlignCenter)
        self.titleLabel.setStyleSheet("""
            QLabel {
                font-size: 20px;
                font-weight: bold;
                color: white;
            }
        """)
        self.layout().insertWidget(0, self.titleLabel, alignment=Qt.AlignHCenter)

        # =======================================
        # Thumbnail Section (between Asset and Description)
        # =======================================
        self.w_thumbnail = QWidget()
        self.lo_thumbnail = QHBoxLayout(self.w_thumbnail)
        self.lo_thumbnail.setContentsMargins(0, 0, 0, 0)
        self.l_thumbnailStr = QLabel("Thumbnail:")
        self.l_thumbnail = QLabel()
        self.lo_thumbnail.addWidget(self.l_thumbnailStr)
        self.lo_thumbnail.addWidget(self.l_thumbnail)
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.w_thumbnail)

        # Separator line after thumbnail
        self.thumbnail_separator = QFrame()
        self.thumbnail_separator.setFrameShape(QFrame.HLine)
        self.thumbnail_separator.setFrameShadow(QFrame.Sunken)
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.thumbnail_separator)

        # =======================================
        # Asset Settings Section
        # =======================================
        self.w_settings = QWidget()
        self.assetSettings_Layout = QVBoxLayout(self.w_settings)
        self.assetSettings_Layout.setContentsMargins(0, 0, 0, 0)

        # Title with line separator
        self.w_assetSettings_header = QWidget()
        self.lo_assetSettings_header = QHBoxLayout(self.w_assetSettings_header)
        self.lo_assetSettings_header.setContentsMargins(0, 0, 0, 0)
        
        self.assetSettings_title = QLabel("Asset Settings")
        self.assetSettings_title.setStyleSheet("font-size: 30; font-weight: bold;")
        
        self.assetSettings_line = QFrame()
        self.assetSettings_line.setFrameShape(QFrame.HLine)
        self.assetSettings_line.setFrameShadow(QFrame.Sunken)
        
        self.lo_assetSettings_header.addWidget(self.assetSettings_title)
        self.lo_assetSettings_header.addWidget(self.assetSettings_line)
        
        self.assetSettings_Layout.addWidget(self.w_assetSettings_header)

        # Asset Info Section
        self.assetInf_header = QWidget()
        self.assetInf_header_layout = QHBoxLayout(self.assetInf_header)
        self.assetInf_header_layout.setContentsMargins(0, 0, 0, 0)
        
        self.assetInf_arrow = QLabel("▶")
        self.assetInf_title = QLabel("Asset Info")
        self.assetInf_title.setStyleSheet("font-weight: bold;")
        self.assetInf_header.mousePressEvent = lambda e: self.toggleSection(self.assetInf_content, self.assetInf_arrow)
        
        self.assetInf_header_layout.addWidget(self.assetInf_arrow)
        self.assetInf_header_layout.addWidget(self.assetInf_title)
        self.assetInf_header_layout.addStretch()
        
        self.assetSettings_Layout.addWidget(self.assetInf_header)

        # Asset Info Content (collapsible)
        self.assetInf_content = QWidget()
        self.assetInf_content_layout = QVBoxLayout(self.assetInf_content)
        self.assetInf_content_layout.setContentsMargins(0, 0, 0, 0)
        self.assetInf_content.setVisible(False)  # Collapsed by default

        # First line: ID Field
        self.assetInf_widget1 = QWidget()
        self.assetInf_layout1 = QHBoxLayout(self.assetInf_widget1)
        self.assetInf_layout1.setContentsMargins(0, 0, 0, 0)
        self.assetInf_layout1.addSpacing(10)

        self.ID_label = QLabel("ID:")
        self.ID_field = QLineEdit()
        self.ID_field.setReadOnly(True)
        self.ID_field.setStyleSheet("QLineEdit { color: grey;}")
        self.createdID = self.id_manager.generate_id(assetType="Default")
        self.ID_field.setFixedWidth(150)
        self.ID_field.setToolTip("Automatically generated asset ID")

        self.assetInf_layout1.addWidget(self.ID_label)
        self.assetInf_layout1.addWidget(self.ID_field)
        self.assetInf_layout1.addStretch()

        self.assetInf_content_layout.addWidget(self.assetInf_widget1)

        # Second line: Ch Dependant and Task Preset
        self.assetInf_widget2 = QWidget()
        self.assetInf_layout2 = QHBoxLayout(self.assetInf_widget2)
        self.assetInf_layout2.setContentsMargins(0, 0, 0, 0)
        self.assetInf_layout2.addSpacing(10)

        # Ch Dependant Checkbox (label in front)
        self.ChDependant_label = QLabel("Ch Dependant:")
        self.ChDependant_check = QCheckBox()
        self.ChDependant_check.setChecked(False)
        self.assetInf_layout2.addWidget(self.ChDependant_label)
        self.assetInf_layout2.addWidget(self.ChDependant_check)
        self.assetInf_layout2.addStretch()

        # Task Preset Section
        self.taskPreset_label = QLabel("Task Preset:")
        self.taskPreset_combobox = QComboBox()
        self.taskPreset_combobox.setSizeAdjustPolicy(QComboBox.AdjustToContents)

        self.assetInf_layout2.addWidget(self.taskPreset_label)
        self.assetInf_layout2.addWidget(self.taskPreset_combobox)

        self.assetInf_content_layout.addWidget(self.assetInf_widget2)

        # Load presets
        presets = self.core.projects.getAssetTaskPresets()
        if presets:
            for preset in presets:
                self.taskPreset_combobox.addItem(preset.get("name", ""), preset)
            
            self.taskPreset_combobox.currentTextChanged.connect(self.updateAssetID)
            
            self.updateAssetID() # Update Asset ID

        # Add spacing inside content
        self.assetInf_content_layout.addSpacing(15)
        
        self.assetSettings_Layout.addWidget(self.assetInf_content)

        # =======================================
        # Additional Settings - Geometry
        # =======================================
        self.geometry_header = QWidget()
        self.geometry_header_layout = QHBoxLayout(self.geometry_header)
        self.geometry_header_layout.setContentsMargins(0, 0, 0, 0)
        
        self.geometry_arrow = QLabel("▶")
        self.geometry_title = QLabel("Geometry")
        self.geometry_title.setStyleSheet("font-weight: bold;")
        self.geometry_header.mousePressEvent = lambda e: self.toggleSection(self.geometry_content, self.geometry_arrow)
        
        self.geometry_header_layout.addWidget(self.geometry_arrow)
        self.geometry_header_layout.addWidget(self.geometry_title)
        self.geometry_header_layout.addStretch()
        
        self.assetSettings_Layout.addWidget(self.geometry_header)

        # Geometry Content (collapsible)
        self.geometry_content = QWidget()
        self.geometry_content_layout = QVBoxLayout(self.geometry_content)
        self.geometry_content_layout.setContentsMargins(0, 0, 0, 0)
        self.geometry_content.setVisible(False)  # Collapsed by default

        self.geometry_widget = QWidget()
        self.geometry_layout = QHBoxLayout(self.geometry_widget)
        self.geometry_layout.setContentsMargins(0, 0, 0, 0)
        self.geometry_layout.addSpacing(10)

        # Subdivision Checkbox
        self.l_subdivision = QLabel("Subdivision:")
        self.chk_subdivision = QCheckBox()
        self.chk_subdivision.setChecked(False)

        # GeoVariants SpinBox
        self.l_geoVariants = QLabel("GeoVariants:")
        self.sb_geoVariants = QSpinBox()
        self.sb_geoVariants.setRange(1, 16)
        self.sb_geoVariants.setValue(1)
        self.sb_geoVariants.setFixedWidth(25)

        self.geometry_layout.addWidget(self.l_subdivision)
        self.geometry_layout.addWidget(self.chk_subdivision)
        self.geometry_layout.addStretch()
        self.geometry_layout.addWidget(self.l_geoVariants)
        self.geometry_layout.addWidget(self.sb_geoVariants)


        self.geometry_content_layout.addWidget(self.geometry_widget)
        
        # Add spacing inside content
        self.geometry_content_layout.addSpacing(15)
        
        self.assetSettings_Layout.addWidget(self.geometry_content)

        # =======================================
        # Additional Settings - Materials
        # =======================================
        self.materials_header = QWidget()
        self.materials_header_layout = QHBoxLayout(self.materials_header)
        self.materials_header_layout.setContentsMargins(0, 0, 0, 0)
        
        self.materials_arrow = QLabel("▶")
        self.materials_title = QLabel("Materials")
        self.materials_title.setStyleSheet("font-weight: bold;")
        self.materials_header.mousePressEvent = lambda e: self.toggleSection(self.materials_content, self.materials_arrow)
        
        self.materials_header_layout.addWidget(self.materials_arrow)
        self.materials_header_layout.addWidget(self.materials_title)
        self.materials_header_layout.addStretch()
        
        self.assetSettings_Layout.addWidget(self.materials_header)

        # Materials Content (collapsible)
        self.materials_content = QWidget()
        self.materials_content_layout = QVBoxLayout(self.materials_content)
        self.materials_content_layout.setContentsMargins(0, 0, 0, 0)
        self.materials_content.setVisible(False)  # Collapsed by default

        self.materials_widget = QWidget()
        self.materials_layout = QHBoxLayout(self.materials_widget)
        self.materials_layout.setContentsMargins(0, 0, 0, 0)
        self.materials_layout.addSpacing(10)

        # TX Size
        self.l_txSize = QLabel("TX Size:")
        self.cb_txSize = QComboBox()
        self.cb_txSize.addItems(["512", "1024", "2048", "4096", "8192", "16384"])
        self.cb_txSize.setCurrentText("1024")

        # MtlVariants SpinBox
        self.l_mtlVariants = QLabel("MtlVariants:")
        self.sb_mtlVariants = QSpinBox()
        self.sb_mtlVariants.setRange(1, 16)
        self.sb_mtlVariants.setValue(1)
        self.sb_mtlVariants.setFixedWidth(25)

        self.materials_layout.addWidget(self.l_txSize)
        self.materials_layout.addWidget(self.cb_txSize)
        self.materials_layout.addStretch()
        self.materials_layout.addWidget(self.l_mtlVariants)
        self.materials_layout.addWidget(self.sb_mtlVariants)

        self.materials_content_layout.addWidget(self.materials_widget)
        self.assetSettings_Layout.addWidget(self.materials_content)

        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.w_settings)

        # =======================================
        # Description Section
        # =======================================
        self.l_info = QLabel("Description:")
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.l_info)
        self.te_text = QTextEdit()
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.te_text)

        # =======================================
        # Metadata Widget
        # =======================================
        import MetaDataWidget # pyright: ignore[reportMissingImports]
        self.w_meta = MetaDataWidget.MetaDataWidget(self.core)
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox)-2, self.w_meta)

        # =======================================
        # Create Button (before buttonBox)
        # =======================================
        self.createBtn = QPushButton("Create 2Loud Asset", self)
        self.createBtn.setIcon(iconC)
        self.createBtn.setToolTip("Create asset using 2Loud pipeline")
        self.createBtn.clicked.connect(self.onLoud2CreateButtonClicked)
        self.layout().insertWidget(self.layout().indexOf(self.buttonBox), self.createBtn)

        # =======================================
        # Thumbnail Setup
        # =======================================
        imgFile = os.path.join(self.core.projects.getFallbackFolder(), "noFileSmall.jpg")
        pmap = self.core.media.getPixmapFromPath(imgFile)
        if pmap:
            self.l_thumbnail.setMinimumSize(pmap.width(), pmap.height())
            self.l_thumbnail.setPixmap(pmap)

        self.l_thumbnail.setContextMenuPolicy(Qt.CustomContextMenu)
        self.l_thumbnail.mouseReleaseEvent = self.previewMouseReleaseEvent
        self.l_thumbnail.customContextMenuRequested.connect(self.rclThumbnail)
        
        self.resize(450, 550)

    def _getAssetTypeFromPreset(self, preset_name):
        ASSET_TYPE_MAP = {
            "ASSET_STATIC": "S",
            "ASSET_DYNAMIC": "D",
            "CHARACTER": "C",
            "ENVIRONMENT": "E",
        }
        return ASSET_TYPE_MAP.get(preset_name)
    
    def updateAssetID(self):
        preset = self.taskPreset_combobox.currentText()
        asset_type = self._getAssetTypeFromPreset(preset)

        if not asset_type:
            self.ID_field.setText("")
            return

        new_id = self.id_manager.generate_id(assetType=asset_type)
        self.ID_field.setText(new_id)

    @err_catcher(name=__name__)
    def sizeHint(self):
        return QSize(450, 450)
    
    def toggleSection(self, section_widget, arrow_label):
        """Toggle visibility of collapsible sections and update arrow"""
        is_visible = section_widget.isVisible()
        section_widget.setVisible(not is_visible)
        # Update arrow: ▶ when collapsed, ▼ when expanded
        arrow_label.setText("▼" if not is_visible else "▶")
    
    def assetOverlapError(self, assetName):
        if self.core.entities.getAsset(assetName):
            title = "⚠️⚠️  ASSET DELATION - EXTREME WARNING  ⚠️⚠️"
            msg = (
                f"Asset already exists. Unable to create, abort mission. "
            )
            self.core.popup(msg, title=title, icon=QMessageBox.Critical)
            return False
        else: return True

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.createBtn.click()
        else:
            super().keyPressEvent(event)

    @err_catcher(name=__name__)
    def previewMouseReleaseEvent(self, event):
        if event.type() == QEvent.MouseButtonRelease:
            if event.button() == Qt.LeftButton:
                self.rclThumbnail()

    @err_catcher(name=__name__)
    def rclThumbnail(self, pos=None):
        rcmenu = QMenu(self)

        copAct = QAction("Capture thumbnail", self)
        copAct.triggered.connect(self.capturePreview)
        rcmenu.addAction(copAct)

        copAct = QAction("Browse thumbnail...", self)
        copAct.triggered.connect(self.browsePreview)
        rcmenu.addAction(copAct)

        clipAct = QAction("Paste thumbnail from clipboard", self)
        clipAct.triggered.connect(self.pastePreviewFromClipboard)
        rcmenu.addAction(clipAct)

        rcmenu.exec_(QCursor.pos())

    @err_catcher(name=__name__)
    def capturePreview(self):
        from PrismUtils import ScreenShot # pyright: ignore[reportMissingImports]

        previewImg = ScreenShot.grabScreenArea(self.core)

        if previewImg:
            previewImg = self.core.media.scalePixmap(
                previewImg,
                self.thumbXres,
                self.thumbYres,
            )
            self.setPixmap(previewImg)

    @err_catcher(name=__name__)
    def pastePreviewFromClipboard(self):
        pmap = self.core.media.getPixmapFromClipboard()
        if not pmap:
            self.core.popup("No image in clipboard.", parent=self)
            return

        pmap = self.core.media.scalePixmap(
            pmap,
            self.thumbXres,
            self.thumbYres,
        )
        self.setPixmap(pmap)

    @err_catcher(name=__name__)
    def browsePreview(self):
        formats = "Image File (*.jpg *.png *.exr)"

        imgPath = QFileDialog.getOpenFileName(
            self, "Select thumbnail-image", self.imgPath, formats
        )[0]

        if not imgPath:
            return

        if os.path.splitext(imgPath)[1] == ".exr":
            pmsmall = self.core.media.getPixmapFromExrPath(
                imgPath,
                width=self.thumbXres,
                height=self.thumbYres,
            )
        else:
            pm = self.core.media.getPixmapFromPath(imgPath)
            if pm.width() == 0:
                warnStr = "Cannot read image: %s" % imgPath
                self.core.popup(warnStr, parent=self)
                return

            pmsmall = self.core.media.scalePixmap(
                pm,
                self.thumbXres,
                self.thumbYres,
            )

        self.setPixmap(pmsmall)

    @err_catcher(name=__name__)
    def setPixmap(self, pmsmall):
        self.pmap = pmsmall
        self.l_thumbnail.setMinimumSize(self.pmap.width(), self.pmap.height())
        self.l_thumbnail.setPixmap(self.pmap)

    @err_catcher(name=__name__)
    def getDescription(self):
        return self.te_text.toPlainText()
    
    @err_catcher(name=__name__)
    def getThumbnail(self):
        return self.pmap
    
    def getDataValues(self):
        values = {
            "id": self.ID_field.text(),
            "description": self.getDescription(),
            "ch_dependant": self.ChDependant_check.isChecked(),
            "asset_type": self.taskPreset_combobox.currentText(),
            "subdivision": self.chk_subdivision.isChecked(),
            "geoVariants": self.sb_geoVariants.value(),
            "txSize": (
                self.cb_txSize.currentText()
                if hasattr(self.cb_txSize, "currentText")
                else self.cb_txSize.value()
            ),
            "mtlVariants": self.sb_mtlVariants.value()
        }
        return values

    def camelCase(self, text):
        path, filename = os.path.split(text)
        filename = filename[:1].lower() + filename[1:]


        return os.path.join(path, filename) if path else filename

    def saveUsdPathEmpty(self, assetName, assetProduct, usdExample, version, save_dir=None, format="usda"):
        if not save_dir: 
            return None

        assetName = self.camelCase(assetName) 

        file_name = f"{assetName}_{assetProduct}_{version}.{format}"
        save_path = os.path.join(save_dir, file_name)
        os.makedirs(save_dir, exist_ok=True)
        usdTemplate = usdExample.replace("[ASSETNAME]", assetName)

        with open(save_path, "w") as f:
            f.write(usdTemplate)
        print(f"USDA saved at: {save_path}")
        return save_path

    def saveUsdCopyPath(self, assetName, assetProduct, version, save_dir=None):
        if not save_dir: 
            return None

        assetName = self.camelCase(assetName) 

        new_file_name = f"{assetName}_{assetProduct}_{version}.usdc"
        old_file_material_path = tVars.placeHolderMaterial
        save_path = os.path.join(save_dir, new_file_name)
        
        import shutil
        shutil.copy(old_file_material_path, save_path)

        print(f"USDA saved at: {save_path}")
        return save_path
    
    def deleteFileFromPath(self, file_path):
        try:
            os.remove(file_path)
        except FileNotFoundError:
            print("File not found:", file_path)
        except PermissionError:
            print("No permission to delete:", file_path)
        
    def removePath(self):
        base = os.path.normpath(self.assetPath)
        full = os.path.normpath(self.path)

        if full.startswith(base):
            relative = full[len(base):].lstrip(os.sep)
        else:
            relative = full

        return relative.replace(os.sep, "/")

    def onLoud2CreateButtonClicked(self):
        #entity = {'type': 'asset', 'asset_path': 'ASSET NAME'}
        #metadata = {'sd': {'value': '1', 'show': True}, 's': {'value': 's', 'show': True}, 'a': {'value': 'a', 'show': True}}

        assetName = self.e_item.text().strip()
        description = self.getDescription()
        thumbnail = self.getThumbnail()

        metValues = self.getDataValues()
        assetName = self.camelCase(assetName) 
        assetCoreName = assetName.split("\\")[-1]

        if not assetName:
            print("No asset name")
            return

        if not description:
            description = ""

        entity = {
            'type': 'asset', 
            'asset_path': f'{assetName}'
        }

        print(f"Asset created in path: {assetName}")

        # Create Mtl and Geo Variants Names

        metadata = {
                    'isAsset2loud': {
                        'value': 'True',
                        'show': False
                    },

                    'id': {
                        'value': metValues["id"],
                        'show': True
                    },

                    'ch_dependant': {
                        'value': str(metValues["ch_dependant"]),
                        'show': True
                    },

                    'min_cam_distance': {
                        'value': '',
                        'show': False
                    },

                    'path': {
                        'value': str(assetName),
                        'show': True
                    },

                    'subdivision': {
                        'value': str(metValues["subdivision"]),
                        'show': False
                    },

                    'geo_variants': {
                        'value': str(metValues["geoVariants"]),
                        'show': True
                    },

                    'geo_names': {
                        'value': "",
                        'show': False
                    },

                    'texture_size': {
                        'value': metValues["txSize"],
                        'show': True
                    },

                    'mtl_variants': {
                        'value': str(metValues["mtlVariants"]),
                        'show': True
                    },

                    'mtl_names': {
                        'value': "",
                        'show': False
                    },

                    'asset_type': {
                        'value': metValues["asset_type"],
                        'show': False
                    }
                }

        result = self.core.entities.createEntity(
            entity=entity,
            description=description, 
            metaData=metadata,
            preview=thumbnail
        )

        preset = self.taskPreset_combobox.currentText()
        if preset == "ASSET_STATIC":
            products = ["asset", "binding", "geometry", "materials", "mesh", "textures"]
            DEPRATMENT_TASKS = [
                ["Concept", ["Concept"]], 
                ["Modeling", ["Variants", "Modeling", "Sculping", "FineDetail"]], 
                ["Texturing", ["Texturing"]], 
                ["LookDev", ["LookDev"]]
            ]
        elif preset == "ENVIRONMENT":
            products = ["environment", "sceneassembly"]
            DEPRATMENT_TASKS = [
                ["Concept", ["Concept"]], 
                ["SceneAssembly", ["Assembly"]], 
                ["MasterLighting", ["Texturing"]]
            ]
        
        filesToDelete = []
        for prod in products:
            path = self.core.products.createProduct(entity=entity, product=f"{prod}")
            print(f"Created product: {prod} {entity}")
            if prod == "asset":
                pt = self.saveUsdPathEmpty(assetCoreName, prod, CUSTOM_ASSET_BASIC_USD, "temp", tVars.TEMP_DIR)
                productInfo = self.core.products.ingestProductVersion([pt], entity, prod)
                self.core.products.updateMasterVersion(productInfo["createdFiles"][0])
                filesToDelete.append(pt)
            if prod == "binding":
                pt = self.saveUsdPathEmpty(assetCoreName, prod, CUSTOM_BINDING_BASIC_USD, "temp", tVars.TEMP_DIR)
                productInfo = self.core.products.ingestProductVersion([pt], entity, prod)
                self.core.products.updateMasterVersion(productInfo["createdFiles"][0])
                filesToDelete.append(pt)
            if prod == "materials":
                pt = self.saveUsdCopyPath(assetCoreName, prod, "temp", tVars.TEMP_DIR)
                productInfo = self.core.products.ingestProductVersion([pt], entity, prod)
                self.core.products.updateMasterVersion(productInfo["createdFiles"][0])
                filesToDelete.append(pt)
            if prod == "environment":
                pt = self.saveUsdPathEmpty(assetCoreName, prod, CUSTOM_ASSET_ENVIORMENT_USD, "temp", tVars.TEMP_DIR)
                productInfo = self.core.products.ingestProductVersion([pt], entity, prod)
                self.core.products.updateMasterVersion(productInfo["createdFiles"][0])
                filesToDelete.append(pt)

            print("Prod created")

        for dep in DEPRATMENT_TASKS:
            self.core.entities.createDepartment(dep[0], entity, createCat=False)
            for task in dep[1]:
                self.core.entities.createCategory(entity, dep[0], task)

        for deleteFile in filesToDelete:
            self.deleteFileFromPath(deleteFile)

        self.core.pb.refreshUI()
        print(result)
        print("created custom 2loud asset")
        print(metadata)


        # Send Metadata to dataBase
        try:
            self.db_ops.updateAsset(new=True, asset_name=assetName, asset_metadata=metadata, operationUser=userOperations.getCurrentUser())
        except Exception as e:
            print(f"Failed to update database for asset {assetName}: {e}")
        try:
            self.db_ops.log(taskname='new_asset', user=userOperations.getUserName(), comment=f"New Asset ({assetName}) Created: {metadata}")
        except Exception as e:
            print(f"Failed to log database entry for asset {assetName}: {e}")

        # Refresh asset id data both in json and database
        self.id_manager.refresh_data()
        self.updateAssetID() # Update Asset ID


    