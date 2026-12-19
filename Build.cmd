@echo off
setlocal
pushd "%~dp0"
python tools\rebuild_sources.py --out build\source-rebuild-local
if errorlevel 1 goto failed
python tools\build_game_v044.py --catalog build\source-rebuild-local\catalog.json --out build\local-loader-init-v044
if errorlevel 1 goto failed
echo Built build\local-loader-init-v044\katakis-auto.d64
popd
exit /b 0
:failed
popd
exit /b 1
