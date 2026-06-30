@echo off

REM =========================
REM PATH SETUP
REM =========================

set STUDIO_ROOT=P:\VFX_Project_30\2LOUD
set PROJECT_ROOT=%STUDIO_ROOT%\Spotlight
set PIPELINE_ROOT=%PROJECT_ROOT%\00_Pipeline

REM =========================
REM MAYA + TOOLS
REM =========================

set MAYA_EXE=C:\Program Files\Autodesk\Maya2026\bin\maya.exe

set MAYA_APP_DIR=%PIPELINE_ROOT%\Plugins\tloudPipeline\programs\MAYA2026\preferences

set PYTHON=C:\Program Files\Prism2\Python311\pythonw.exe

REM =========================
REM ICON PATH FIX (IMPORTANT)
REM =========================

set XBMLANGPATH=%XBMLANGPATH%;%PIPELINE_ROOT%\Plugins\tloud\Scripts\studioPrograms\Programs\MAYA2026\images

REM =========================
REM GET FILEPATH ARGUMENT
REM =========================

set FILEPATH=%~1

REM =========================
REM LAUNCH MAYA (WITH FILE IF PROVIDED)
REM =========================

if "%FILEPATH%"=="" (
    start "" "%MAYA_EXE%"
) else (
    start "" "%MAYA_EXE%" "%FILEPATH%"
)

exit