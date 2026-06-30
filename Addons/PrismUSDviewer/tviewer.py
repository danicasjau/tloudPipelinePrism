# ///////////////////////////////////////////////////////////////////////////////////////
# tviewer - Main USD viewer with render modes and variant selection menu system
# by 2LOUD - Hydra-based real-time USD visualization with advanced material controls
# ///////////////////////////////////////////////////////////////////////////////////////


"""
TViewer: PyQt6/PySide6-based Hydra USD viewer.
Adds playback controls and frame display.
"""

import sys

from Prism_tloudPipeline_Variables import tloudVariables
tVars = tloudVariables()

sys.path.append(tVars.PRISM_PYSIDE_PATH)
sys.path.append(tVars.HOUDINI_BIN)

from Addons.PrismUSDviewer.usdt import Usd, UsdUtils, UsdGeom, UsdAppUtils, UsdLux
from Addons.PrismUSDviewer.usdt import StageView

import os
import sys

# ── PySide6: QAction and QActionGroup live in QtGui, NOT QtWidgets ──
from PySide6 import QtWidgets, QtCore, QtGui
from PySide6.QtGui import QAction, QActionGroup

from Addons.PrismUSDviewer.timeline import TimelineWidget


# Define the main widget and application
class TViewer(QtWidgets.QMainWindow):
    movementConnection = QtCore.Signal(dict)
    llmConnection = QtCore.Signal(dict)

    def __init__(self, stage=None, camera=None):
        super(TViewer, self).__init__()
        self.model = StageView.DefaultDataModel()
        self.view = StageView(dataModel=self.model)

        self.timeline = TimelineWidget()

        central_widget = QtWidgets.QWidget()
        self.setCentralWidget(central_widget)

        self.main_layout = QtWidgets.QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(2)

        self.view.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.timeline.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

        self.main_layout.addWidget(self.view, stretch=1)
        self.main_layout.addWidget(self.timeline, stretch=0)

        self.main_layout.setStretch(0, 1)
        self.main_layout.setStretch(1, 0)

        self.timeline.frameChanged.connect(self.on_frame_changed)
        self.timeline.playbackStarted.connect(self.on_playback_started)
        self.timeline.playbackStopped.connect(self.on_playback_stopped)

        self.config_win = None

        menu_bar = QtWidgets.QMenuBar(self)
        self._set_window_menu(menu_bar)
        self._set_render_mode_menu(menu_bar)
        self._variant_menu = None
        self._set_variant_sets_menu(menu_bar)
        self.layout().setMenuBar(menu_bar)

        self.logo_widget = None
        self.logo_visible = None

        if stage:
            self.setStage(stage)


    # ─────────────────────────────────────────────────────────────────────────
    #  RENDER MODE MENU
    # ─────────────────────────────────────────────────────────────────────────

    def _set_render_mode_menu(self, menu_bar: QtWidgets.QMenuBar):
        render_menu = menu_bar.addMenu("Render Mode")

        proxy_action = QAction("Proxy", self)
        proxy_action.setCheckable(True)
        proxy_action.setStatusTip("Display proxy / guide geometry")
        proxy_action.triggered.connect(lambda: self._set_render_mode("guide"))

        render_action = QAction("Render", self)
        render_action.setCheckable(True)
        render_action.setChecked(True)
        render_action.setStatusTip("Display full render geometry")
        render_action.triggered.connect(lambda: self._set_render_mode("default"))

        mode_group = QActionGroup(self)
        mode_group.setExclusive(True)
        mode_group.addAction(proxy_action)
        mode_group.addAction(render_action)

        render_menu.addAction(proxy_action)
        render_menu.addAction(render_action)

        self._proxy_action = proxy_action
        self._render_action = render_action

    def _set_render_mode(self, mode: str):
        stage = self.model.stage
        if not stage:
            print("No stage loaded.")
            return

        for prim in stage.Traverse():
            if prim.IsA(UsdGeom.Imageable):
                UsdGeom.ModelAPI.Apply(prim)
                model_api = UsdGeom.ModelAPI(prim)
                model_api.GetModelDrawModeAttr().Set(mode)

        self.view.updateView(resetCam=False, forceComputeBBox=False)
        print(f"Render mode set to: {mode}")


    # ─────────────────────────────────────────────────────────────────────────
    #  VARIANT SETS MENU
    # ─────────────────────────────────────────────────────────────────────────

    def _set_variant_sets_menu(self, menu_bar: QtWidgets.QMenuBar):
        variant_menu = menu_bar.addMenu("Variants")
        variant_menu.aboutToShow.connect(self._populate_variant_menu)
        self._variant_menu = variant_menu

    def _populate_variant_menu(self):
        self._variant_menu.clear()

        stage = self.model.stage
        if not stage:
            no_stage = QAction("No stage loaded", self)
            no_stage.setEnabled(False)
            self._variant_menu.addAction(no_stage)
            return

        found_any = False

        for prim in stage.Traverse():
            variant_sets = prim.GetVariantSets()
            names = variant_sets.GetNames()
            if not names:
                continue

            found_any = True
            prim_menu = self._variant_menu.addMenu(str(prim.GetPath()))

            for vs_name in names:
                vs = variant_sets.GetVariantSet(vs_name)
                vs_menu = prim_menu.addMenu(vs_name)

                available = vs.GetVariantNames()
                current   = vs.GetVariantSelection()

                action_group = QActionGroup(vs_menu)
                action_group.setExclusive(True)

                for variant_name in available:
                    action = QAction(variant_name, vs_menu)
                    action.setCheckable(True)
                    action.setChecked(variant_name == current)

                    # Default args capture to avoid closure-in-loop bug
                    action.triggered.connect(
                        lambda checked, _prim=prim, _vs=vs_name, _v=variant_name:
                            self._select_variant(_prim, _vs, _v)
                    )

                    action_group.addAction(action)
                    vs_menu.addAction(action)

        if not found_any:
            no_vars = QAction("No variant sets found", self)
            no_vars.setEnabled(False)
            self._variant_menu.addAction(no_vars)

    def _select_variant(self, prim, variant_set_name: str, variant_name: str):
        vs = prim.GetVariantSets().GetVariantSet(variant_set_name)
        vs.SetVariantSelection(variant_name)
        self.view.updateView(resetCam=False, forceComputeBBox=True)
        print(f"Variant set: {prim.GetPath()} / {variant_set_name} = {variant_name}")


    # ─────────────────────────────────────────────────────────────────────────
    #  EXISTING METHODS
    # ─────────────────────────────────────────────────────────────────────────

    def setCamera(self, stage, cameraPath):
        print("Setting camera:", cameraPath)

        camera_prim = stage.GetPrimAtPath(cameraPath)
        if not camera_prim or not camera_prim.IsValid():
            raise RuntimeError(f"Camera not found or invalid: {cameraPath}")

        self.model.stage = stage
        self.model.viewSettings.cameraPrimPath = camera_prim.GetPath()
        self.view.updateView(resetCam=False, forceComputeBBox=True)

        try:
            self.view.fitToStage()
        except Exception as e:
            print("Warning: fitToStage failed:", e)

        self.view.setMouseTracking(False)
        self.view.setFocusPolicy(QtCore.Qt.NoFocus)
        self.view.setEnabled(False)

        self.camera = camera_prim
        print("Camera successfully applied:", cameraPath)


    def setStage(self, stage):
        self.model.stage = stage
        earliest = Usd.TimeCode.EarliestTime()
        self.model.currentFrame = Usd.TimeCode(earliest)

        frames = 42

        if stage.HasAuthoredTimeCodeRange():
            self.timeline.setVisible(True)
            self.timeline.setStartFrame(stage.GetStartTimeCode())
            self.timeline.setEndFrame(frames)
            self.timeline.framesPerSecond = stage.GetFramesPerSecond()
        else:
            self.timeline.setStartFrame(stage.GetStartTimeCode() + 1)
            self.timeline.setEndFrame(frames + 1)
            self.timeline.setVisible(False)

    def closeEvent(self, event):
        self.timeline.playing = False
        self.view.closeRenderer()

    def reopenStage(self, path):
        if not path or not os.path.exists(path):
            raise RuntimeError(f"USD path does not exist: {path}")

        if self.model.stage:
            try:
                self.view.closeRenderer()
            except Exception:
                pass
            self.model.stage = None

        stage = Usd.Stage.Open(path)
        if not stage:
            raise RuntimeError(f"Failed to open USD stage: {path}")

        self.model.stage = stage
        self.model.currentFrame = Usd.TimeCode(Usd.TimeCode.EarliestTime())

        if stage.HasAuthoredTimeCodeRange():
            self.timeline.setVisible(True)
            self.timeline.setStartFrame(stage.GetStartTimeCode())
            self.timeline.setEndFrame(stage.GetEndTimeCode())
            self.timeline.framesPerSecond = stage.GetFramesPerSecond()
        else:
            self.timeline.setVisible(False)

        self.view.updateView(resetCam=True, forceComputeBBox=True)

    def on_frame_changed(self, value, playback):
        self.model.currentFrame = Usd.TimeCode(value)

        try:
            frame_val = int(self.model.currentFrame.GetValue())
        except Exception:
            frame_val = self.model.currentFrame.GetValue()

        self.setWindowTitle(f"Frame: {frame_val}")

        if int(self.model.currentFrame.GetValue()) == 1:
            self.movementConnection.emit({"frame": int(self.model.currentFrame.GetValue())})

        if playback:
            self.view.updateForPlayback()
        else:
            self.view.updateView()

    def _set_window_menu(self, menu_bar: QtWidgets.QMenuBar):
        control_menu = menu_bar.addMenu("Controls")

        play_action = QAction("Play", self)
        play_action.triggered.connect(lambda: self.timeline.toggle_play())
        control_menu.addAction(play_action)

        def reloadCamera():
            print("reloading camera")
            self.view.updateView(resetCam=False, forceComputeBBox=True)

        recenter_action = QAction("Recenter View", self)
        recenter_action.triggered.connect(reloadCamera)
        control_menu.addAction(recenter_action)

    def on_playback_stopped(self):
        self.model.playing = False
        self.view.updateView()

    def on_playback_started(self):
        self.model.playing = True
        self.view.updateForPlayback()

    def keyPressEvent(self, event):
        key = event.key()
        if key == QtCore.Qt.Key_Space:
            self.timeline.toggle_play()
        elif key == QtCore.Qt.Key_F:
            self.view.updateView(resetCam=False, forceComputeBBox=True)