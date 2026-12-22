@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
set "STREAMLIT_GLOBAL_DEVELOPMENT_MODE=false"
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\RestoLinkAI\env24\Scripts\python.exe"
if exist "%PY%" goto paquets
set "RL_PY="
for %%V in (3.13 3.12 3.11) do (
    py -%%V -c "import struct,sys;sys.exit(struct.calcsize('P')!=8)" >nul 2>&1
    if not errorlevel 1 (
        set "RL_PY=py -%%V"
        goto installation
    )
)
python -c "import sys,struct;sys.exit(not (struct.calcsize('P')==8 and (3,11)<=sys.version_info[:2]<=(3,13)))" >nul 2>&1
if errorlevel 1 (
    echo Installer Python 3.11, 3.12 ou 3.13 en 64 bits.
    goto erreur
)
set "RL_PY=python"
:installation
%RL_PY% -m venv "%LOCALAPPDATA%\RestoLinkAI\env24"
if errorlevel 1 goto erreur
:paquets
"%PY%" -c "import pandas,numpy,sklearn,streamlit,altair" >nul 2>&1
if not errorlevel 1 goto calcul
echo Installation initiale des dependances dans un environnement isole. Internet requis.
"%PY%" -m pip install --disable-pip-version-check numpy==2.3.5 pandas==2.2.3 scikit-learn==1.8.0 streamlit==1.52.2 altair==6.4.0
if errorlevel 1 goto erreur
:calcul
"%PY%" analyse.py
if errorlevel 1 goto erreur
echo Laisser cette fenetre ouverte. Adresse locale http://localhost:8501
echo Pour quitter, utiliser Ctrl+C.
"%PY%" -m streamlit run assistant.py --server.address=127.0.0.1 --server.port=8501 --server.fileWatcherType=none --server.headless=false --browser.serverAddress=localhost --browser.gatherUsageStats=false --theme.base=dark --theme.primaryColor="#FFB65F" --theme.backgroundColor="#131918" --theme.secondaryBackgroundColor="#1D2824" --theme.textColor="#F7F1E3"
if errorlevel 1 goto erreur
exit /b 0
:erreur
echo Le lancement a echoue. Lire le message ci-dessus.
pause
exit /b 1
