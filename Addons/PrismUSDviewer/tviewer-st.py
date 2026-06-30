# ///////////////////////////////////////////////////////////////////////////////////////
# tviewer-st - Standalone USD viewer with timeline and playback (stream mode)
# by 2LOUD - Hydra-based real-time USD visualization with playback controls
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
from PySide6 import QtWidgets, QtCore


from Addons.PrismUSDviewer.timeline import TimelineWidget
#from configuration.confwin import ConfigSubWindow
#from configuration import configuration as config



# Define the main widget and application
class TViewer(QtWidgets.QMainWindow):
    movementConnection = QtCore.Signal(dict)
    llmConnection = QtCore.Signal(dict)

    def __init__(self, stage=None, camera=None):
        super(TViewer, self).__init__()
        self.model = StageView.DefaultDataModel()
        self.view = StageView(dataModel=self.model)

        ############ SET CAMERA
        #self.setCamera(stage, config.usd_camera_path)

        self.timeline = TimelineWidget()

        central_widget = QtWidgets.QWidget()
        self.setCentralWidget(central_widget)

        self.main_layout = QtWidgets.QVBoxLayout(central_widget)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(2)

        # Make the StageView expand to fill all available space,
        # keep the timeline at its preferred (fixed) height.
        self.view.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Expanding)
        self.timeline.setSizePolicy(QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Fixed)

        self.main_layout.addWidget(self.view, stretch=1)
        self.main_layout.addWidget(self.timeline, stretch=0)

        # Ensure stretch factors so the view gets all extra space.
        self.main_layout.setStretch(0, 1)
        self.main_layout.setStretch(1, 0)
        
        self.timeline.frameChanged.connect(self.on_frame_changed)
        self.timeline.playbackStarted.connect(self.on_playback_started)
        self.timeline.playbackStopped.connect(self.on_playback_stopped)

        self.config_win = None

        menu_bar = QtWidgets.QMenuBar(self)
        self._set_window_menu(menu_bar)
        self.layout().setMenuBar(menu_bar)

        self.logo_widget = None
        self.logo_visible = None

        if stage:
            self.setStage(stage)


    def setCamera(self, stage, cameraPath):
        print("Setting camera:", cameraPath)

        camera_prim = stage.GetPrimAtPath(cameraPath)
        if not camera_prim or not camera_prim.IsValid():
            raise RuntimeError(f"Camera not found or invalid: {cameraPath}")

        # --- STEP 0: make sure model knows the stage ---
        self.model.stage = stage  # <-- this fixes the NoneType error

        # --- STEP 1: assign USD camera path to StageView ---
        self.model.viewSettings.cameraPrimPath = camera_prim.GetPath()

        # --- STEP 2: update view ---
        self.view.updateView(resetCam=False, forceComputeBBox=True)

        # --- STEP 3: optional fit to stage ---
        try:
            self.view.fitToStage()
        except Exception as e:
            print("Warning: fitToStage failed:", e)

        # --- STEP 4: optional UI lock ---
        self.view.setMouseTracking(False)
        self.view.setFocusPolicy(QtCore.Qt.NoFocus)
        self.view.setEnabled(False)

        # --- STEP 5: keep camera reference ---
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
            self.timeline.setEndFrame(frames)#stage.GetEndTimeCode())
            self.timeline.framesPerSecond = stage.GetFramesPerSecond()
        else:
            self.timeline.setStartFrame(stage.GetStartTimeCode() + 1)
            self.timeline.setEndFrame(frames + 1)
            self.timeline.setVisible(False)

    def closeEvent(self, event):
        self.timeline.playing = False
        self.view.closeRenderer()

    def reopenStage(self, path):
        """
        Completely reopen a USD stage from the given path and refresh the viewer.
        """
        import os
        from Addons.PrismUSDviewer.usdt import Usd

        if not path or not os.path.exists(path):
            raise RuntimeError(f"USD path does not exist: {path}")

        # --- Close current stage properly ---
        if self.model.stage:
            try:
                # Close Hydra renderer to release previous resources
                self.view.closeRenderer()
            except Exception:
                pass
            self.model.stage = None

        # --- Open new USD stage ---
        stage = Usd.Stage.Open(path)
        if not stage:
            raise RuntimeError(f"Failed to open USD stage: {path}")

        # --- Assign new stage to the model ---
        self.model.stage = stage
        self.model.currentFrame = Usd.TimeCode(Usd.TimeCode.EarliestTime())

        # --- Reset timeline ---
        if stage.HasAuthoredTimeCodeRange():
            self.timeline.setVisible(True)
            self.timeline.setStartFrame(stage.GetStartTimeCode())
            self.timeline.setEndFrame(stage.GetEndTimeCode())
            self.timeline.framesPerSecond = stage.GetFramesPerSecond()
        else:
            self.timeline.setVisible(False)

        # --- Refresh the view ---
        self.view.updateView(resetCam=True, forceComputeBBox=True)


    def on_frame_changed(self, value, playback):
        self.model.currentFrame = Usd.TimeCode(value)

        # Update the label text with the current frame value
        try:
            frame_val = int(self.model.currentFrame.GetValue())
        except Exception:
            frame_val = self.model.currentFrame.GetValue()

        self.setWindowTitle(f"Frame: {frame_val}")

        if int(self.model.currentFrame.GetValue()) == 1: #% (196*2) 
            self.movementConnection.emit({"frame": int(self.model.currentFrame.GetValue())})

        if playback:
            self.view.updateForPlayback()
        else:
            self.view.updateView()

    def _set_window_menu(self, menu_bar: QtWidgets.QMenuBar):
        control_menu = menu_bar.addMenu("Controls")

        # Play
        play_action = control_menu.addAction("Play")
        play_action.triggered.connect(lambda: self.timeline.toggle_play())
        control_menu.addAction(play_action)

        def reloadCamera():
            print("reloading camera")
            self.view.updateView(resetCam=False, forceComputeBBox=True)

        # Recenter
        recenter_action = control_menu.addAction("Recenter View")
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
