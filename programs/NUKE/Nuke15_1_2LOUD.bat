REM 2LOUD Nuke Launcher
REM ===============================


REM ----- Set Studio root -----
set STUDIO_ROOT=P:\VFX_Project_30

REM ----- Set project root -----
set PROJECT_ROOT=%STUDIO_ROOT%\demoProject\2LOUD




REM ----- Splash -----
set NUKE_SPLASH_PATH=%PROJECT_ROOT%\00_Pipeline\Plugins\StudioPrograms\Programs\NUKE\images\NukeXSplashScreen.png;

REM ----- Scripts & Plugins folder -----
set NUKE_PATH=%PROJECT_ROOT%\00_Pipeline\Plugins\StudioPrograms\Programs\NUKE;%PROJECT_ROOT%\00_Pipeline\Plugins\StudioPrograms\Programs\NUKE\plugins;%NUKE_PATH%

REM ----- Launch Nuke -----
start "" "E:\Programs\Foundry\Nuke\Nuke_v15\Nuke15.1.exe" "-nukex"
