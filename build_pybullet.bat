@echo off
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
cd /d D:\ROBO\brewbot
.venv\Scripts\pip.exe install pybullet==3.2.6 --no-build-isolation
