import os
import sys
import time
from threading import Thread
from pathlib import Path
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QPixmap, QColor, QImage, qRgba, qRed, qGreen, qBlue, qAlpha
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QComboBox, QDoubleSpinBox, 
    QFormLayout, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, 
    QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, 
    QToolBar, QVBoxLayout, QWidget, QSlider
)

import render as renderer


class ImageViewer(QGraphicsView):
    def __init__(self):
        super().__init__()

        self.scene = QGraphicsScene()
        self.scene.setBackgroundBrush(QColor(30, 30, 30))  
        self.setScene(self.scene)

        self.zoom = 0
        # Tracks clean, non-destructive original pixmaps
        self.base_pixmaps = {}  # Map: QGraphicsPixmapItem -> Original clean QPixmap

        self.setDragMode(QGraphicsView.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorUnderMouse)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)

    def add_image(self, path):
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return False  

        item = QGraphicsPixmapItem(pixmap)
        item.setTransformationMode(Qt.SmoothTransformation)
        self.scene.addItem(item)
        
        self.base_pixmaps[item] = pixmap
        self.reorganize_grid()
        return True

    def apply_color_grading(self, exposure, contrast, saturation):
        """
        Applies non-destructive grading using a safe math-lookup method over
        the image scanlines. Safe from memory allocation faults.
        """
        if not self.base_pixmaps:
            return

        # Precompute color remapping tables (0-255) to speed up execution loops
        exp_factor = 2.0 ** exposure
        
        lut = bytearray(255 + 1)
        for i in range(256):
            # 1. Apply Exposure
            val = i * exp_factor
            # 2. Apply Contrast around 128 (0.5 mid gray)
            val = 128.0 + (val - 128.0) * contrast
            # Clamp value into valid byte bounds
            lut[i] = max(0, min(255, int(val)))

        # Process matching image elements
        for item, original_pixmap in self.base_pixmaps.items():
            img = original_pixmap.toImage().convertToFormat(QImage.Format_ARGB32)
            width = img.width()
            height = img.height()

            # Iterate through pixel scanlines safely using built-in indexing
            for y in range(height):
                for x in range(width):
                    pixel = img.pixel(x, y)
                    
                    # Pull channels out using standard Qt unpacking masks
                    r = qRed(pixel)
                    g = qGreen(pixel)
                    b = qBlue(pixel)
                    a = qAlpha(pixel)

                    # Apply exposure and contrast via the lookup table
                    r_mod = lut[r]
                    g_mod = lut[g]
                    b_mod = lut[b]

                    # Apply Saturation if needed
                    if saturation != 1.0:
                        luminance = int(0.299 * r_mod + 0.587 * g_mod + 0.114 * b_mod)
                        r_mod = max(0, min(255, int(luminance + (r_mod - luminance) * saturation)))
                        g_mod = max(0, min(255, int(luminance + (g_mod - luminance) * saturation)))
                        b_mod = max(0, min(255, int(luminance + (b_mod - luminance) * saturation)))

                    img.setPixel(x, y, qRgba(r_mod, g_mod, b_mod, a))

            item.setPixmap(QPixmap.fromImage(img))

    def clear_viewer(self):
        self.scene.clear()
        self.base_pixmaps.clear()

    def reorganize_grid(self):
        pixmap_items = [i for i in self.scene.items() if isinstance(i, QGraphicsPixmapItem)]
        pixmap_items.reverse() 

        for idx, item in enumerate(pixmap_items):
            pix = item.pixmap()
            if pix.isNull():
                continue
            img_w = pix.width()
            img_h = pix.height()

            row = idx // 3
            col = idx % 3
            item.setPos(col * img_w, row * img_h)

        self.scene.setSceneRect(self.scene.itemsBoundingRect())
        self.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def set_single_placeholder(self, pixmap):
        self.clear_viewer()
        item = QGraphicsPixmapItem(pixmap)
        item.setTransformationMode(Qt.SmoothTransformation)
        self.scene.addItem(item)
        self.base_pixmaps[item] = pixmap
        self.scene.setSceneRect(self.scene.itemsBoundingRect())
        self.fitInView(self.scene.sceneRect(), Qt.KeepAspectRatio)

    def wheelEvent(self, event):
        zoom_in = 1.15
        zoom_out = 1 / zoom_in
        max_zoom = 80
        min_zoom = -2

        if event.angleDelta().y() > 0:
            if self.zoom < max_zoom:
                self.scale(zoom_in, zoom_in)
                self.zoom += 1
        else:
            if self.zoom > min_zoom:
                self.scale(zoom_out, zoom_out)
                self.zoom -= 1


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("USD Karma Viewer Pro")
        self.resize(1500, 950)

        self.main_widget = QWidget()
        self.setCentralWidget(self.main_widget)
        self.root_layout = QVBoxLayout(self.main_widget)
        self.root_layout.setContentsMargins(5, 5, 5, 5)
        self.root_layout.setSpacing(5)

        self.settings_panel = QWidget()
        self.settings_panel.setObjectName("TopSettingsPanel")
        self.settings_panel.setStyleSheet("#TopSettingsPanel { background-color: #2b2b2b; border-radius: 4px; }")
        self.setup_top_settings_ui()
        self.root_layout.addWidget(self.settings_panel)

        self.viewer = ImageViewer()
        self.root_layout.addWidget(self.viewer)

        self.current_usd = None
        self.timer = None
        self.create_toolbar()

    def create_toolbar(self):
        toolbar = QToolBar("TopBar")
        toolbar.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, toolbar)

        open_action = QAction("Load USD", self)
        open_action.triggered.connect(self.load_usd_file)
        toolbar.addAction(open_action)

        copy_action = QAction("Copy Adjusted Composite to Clipboard", self)
        copy_action.triggered.connect(self.copy_to_clipboard)
        toolbar.addAction(copy_action)

        save_action = QAction("Save Adjusted Mosaic As...", self)
        save_action.triggered.connect(self.save_graded_composite)
        toolbar.addAction(save_action)

    def setup_top_settings_ui(self):
        hbox = QHBoxLayout(self.settings_panel)
        hbox.setContentsMargins(10, 5, 10, 5)
        hbox.setSpacing(15)

        form1 = QFormLayout()
        form1.setSpacing(4)
        self.device_combo = QComboBox()
        self.device_combo.addItems(["xpu", "cpu"])
        form1.addRow("Karma Device", self.device_combo)

        self.size_combo = QComboBox()
        self.size_combo.addItems(["512", "1024"])
        form1.addRow("Render Size", self.size_combo)
        hbox.addLayout(form1)

        form2 = QFormLayout()
        form2.setSpacing(4)
        self.cam_distance = QDoubleSpinBox()
        self.cam_distance.setRange(0.1, 10000.0)
        self.cam_distance.setValue(5.0)
        form2.addRow("Cam Distance", self.cam_distance)

        self.focal_length = QDoubleSpinBox()
        self.focal_length.setRange(1.0, 500.0)
        self.focal_length.setValue(50.0)
        form2.addRow("Focal Length", self.focal_length)
        hbox.addLayout(form2)

        form3 = QFormLayout()
        form3.setSpacing(2)
        
        self.exp_slider = QSlider(Qt.Horizontal)
        self.exp_slider.setRange(-200, 200)
        self.exp_slider.setValue(0)
        self.exp_slider.valueChanged.connect(self.on_filters_changed)
        form3.addRow("Exposure", self.exp_slider)

        self.con_slider = QSlider(Qt.Horizontal)
        self.con_slider.setRange(50, 150)
        self.con_slider.setValue(100)
        self.con_slider.valueChanged.connect(self.on_filters_changed)
        form3.addRow("Contrast", self.con_slider)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setRange(0, 200)
        self.sat_slider.setValue(100)
        self.sat_slider.valueChanged.connect(self.on_filters_changed)
        form3.addRow("Saturation", self.sat_slider)
        hbox.addLayout(form3)

        vbox_actions = QVBoxLayout()
        self.render_button = QPushButton("Render Scene")
        self.render_button.setFixedHeight(32)
        self.render_button.clicked.connect(self.render_scene)
        vbox_actions.addWidget(self.render_button)

        self.info_label = QLabel("No USD target loaded.")
        self.info_label.setStyleSheet("color: #aaaaaa;")
        vbox_actions.addWidget(self.info_label)
        hbox.addLayout(vbox_actions)

    def on_filters_changed(self):
        exposure = self.exp_slider.value() / 100.0
        contrast = self.con_slider.value() / 100.0
        saturation = self.sat_slider.value() / 100.0
        self.viewer.apply_color_grading(exposure, contrast, saturation)

    def copy_to_clipboard(self):
        self.viewer.scene.clearSelection()
        rect = self.viewer.viewport().rect()
        pixmap = self.viewer.grab(rect)
        QApplication.clipboard().setPixmap(pixmap)
        self.statusBar().showMessage("Color-graded composite copied to clipboard!", 3000)

    def save_graded_composite(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, "Save Graded Composite As", "graded_render.png", "PNG Files (*.png)"
        )
        if filename:
            rect = self.viewer.viewport().rect()
            pixmap = self.viewer.grab(rect)
            pixmap.save(filename)
            self.statusBar().showMessage(f"Graded composite saved to: {os.path.basename(filename)}", 3000)

    def load_usd_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Load USD Asset", "", "USD Files (*.usd *.usda *.usdc)"
        )
        if not filename:
            return

        self.current_usd = filename
        self.info_label.setText(f"Active Asset: {os.path.basename(filename)}")

        placeholder = QPixmap(800, 500)
        placeholder.fill(Qt.darkGray)
        self.viewer.set_single_placeholder(placeholder)

    def render_scene(self):
        if not self.current_usd:
            QMessageBox.warning(self, "No USD Target", "Please load a USD asset definition file first.")
            return

        self.viewer.clear_viewer()
        self.exp_slider.setValue(0)
        self.con_slider.setValue(100)
        self.sat_slider.setValue(100)

        temp_folder = Path(os.path.join(tempfile.gettempdir(), "assetviewer"))
        self.path_ = temp_folder
        self.expected_images = 6
        self.loaded_images = set()

        if temp_folder.exists():
            for file in temp_folder.iterdir():
                if file.is_file():
                    file.unlink()

        Thread(target=self.run_render_and_watch, daemon=True).start()

        if self.timer is not None:
            self.killTimer(self.timer)
        self.timer = self.startTimer(300)

    def run_render_and_watch(self):
        renderer.fastRun(self.getArguments())

    def timerEvent(self, event):
        self.check_new_images()

    def is_file_ready(self, filepath):
        try:
            if not os.path.exists(filepath):
                return False
            size_1 = os.path.getsize(filepath)
            if size_1 == 0:
                return False
            time.sleep(0.05) 
            size_2 = os.path.getsize(filepath)
            return size_1 == size_2
        except (Exception, PermissionError):
            return False

    def check_new_images(self):
        if not hasattr(self, "path_") or not os.path.exists(self.path_):
            return

        files = sorted([
            f for f in os.listdir(self.path_)
            if f.lower().endswith((".png", ".jpg", ".jpeg"))
        ])

        new_files = [f for f in files if f not in self.loaded_images]

        for f in new_files:
            full_path = os.path.join(self.path_, f)
            if not self.is_file_ready(full_path):
                continue 

            success = self.viewer.add_image(full_path)
            if success:
                self.loaded_images.add(f)
                self.on_filters_changed()

        if len(self.loaded_images) >= self.expected_images:
            self.killTimer(self.timer)
            self.timer = None

    def getArguments(self):
        device = self.device_combo.currentText()
        cam_distance = self.cam_distance.value()
        focal_length = self.focal_length.value()
        render_size = self.size_combo.currentText()
        usd_path = self.current_usd if self.current_usd else ""
        temp_folder = Path(os.path.join(tempfile.gettempdir(), "assetviewer"))

        return [
            "--asset_url", str(usd_path),
            "--system", device.lower(),
            "--output_root", str(temp_folder),
            "--cam_distance", str(float(cam_distance)),
            "--focal_length", str(float(focal_length)),
            "--size", str(int(render_size)),
        ]


if __name__ == "__main__":
    app = QApplication([])
    window = MainWindow()
    window.show()
    sys.exit(app.exec())