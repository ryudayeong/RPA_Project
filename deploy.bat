@echo off
chcp 65001 >nul 2>&1
setlocal

set SERVER=root@172.20.10.158
set REMOTE_DIR=/root/rpa-project
set ARCHIVE=rpa-deploy.tar.gz

echo ====================================
echo  RPA Deploy to %SERVER%
echo ====================================

cd /d "%~dp0"

:: 1. Build frontend locally
echo.
echo [1/4] Building frontend...
cd frontend
call npm run build 2>nul
cd ..
echo Done.

:: 2. Create archive (exclude venv, node_modules, .git, output, __pycache__)
echo.
echo [2/4] Creating archive...
if exist %ARCHIVE% del %ARCHIVE%
tar -czf %ARCHIVE% --exclude=venv --exclude=node_modules --exclude=.git --exclude=output --exclude=__pycache__ --exclude=*.pyc --exclude=%ARCHIVE% -C . .
echo Done. (%ARCHIVE%)

:: 3. Upload to server
echo.
echo [3/4] Uploading to %SERVER%:%REMOTE_DIR%...
ssh %SERVER% "mkdir -p %REMOTE_DIR%"
scp %ARCHIVE% %SERVER%:%REMOTE_DIR%/%ARCHIVE%
echo Done.

:: 4. Remote setup + start
echo.
echo [4/4] Setting up on server...
ssh %SERVER% "cd %REMOTE_DIR% && tar -xzf %ARCHIVE% && rm -f %ARCHIVE% && chmod +x server-start.sh && bash server-start.sh"

:: Cleanup local archive
del %ARCHIVE% 2>nul

echo.
echo ====================================
echo  Deploy complete!
echo  http://172.20.10.158:8000
echo ====================================
pause
