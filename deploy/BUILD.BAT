@echo off
chcp 65001 >nul
REM Smart English — RUN-SERVER.exe yig'ish (Go + Vite/React/TS)
REM Go va Node bo'lmasa: winget -> choco -> scoop -> rasmiy saytdan portable yuklab olish.
REM Hech biri ishlamasa ham, aniq xabar bilan to'xtaydi.
setlocal EnableDelayedExpansion
cd /d "%~dp0\.."
set "TOOLS=%CD%\tools"
if not exist "%TOOLS%" mkdir "%TOOLS%"
set "GO_VER=1.22.5"
set "NODE_VER=v20.18.0"

REM ================= GO =================
set "GO_EXE="
where go >nul 2>nul && set "GO_EXE=go"
if not defined GO_EXE (
  echo [*] Go topilmadi — o'rnatishga harakat qilinmoqda...
  where winget >nul 2>nul && (
    echo [1/4] winget orqali Go o'rnatilmoqda...
    winget install --id GoLang.Go -e --accept-source-agreements --accept-package-agreements >nul 2>&1
    set "PATH=%PATH%;C:\Program Files\Go\bin"
    where go >nul 2>nul && set "GO_EXE=go"
  )
)
if not defined GO_EXE (
  where choco >nul 2>nul && (
    echo [2/4] Chocolatey orqali Go o'rnatilmoqda...
    choco install golang -y >nul 2>&1
    set "PATH=%PATH%;C:\Program Files\Go\bin"
    where go >nul 2>nul && set "GO_EXE=go"
  )
)
if not defined GO_EXE (
  where scoop >nul 2>nul && (
    echo [3/4] Scoop orqali Go o'rnatilmoqda...
    scoop install go >nul 2>&1
    where go >nul 2>nul && set "GO_EXE=go"
  )
)
if not defined GO_EXE (
  echo [4/4] Rasmiy saytdan portable Go yuklanmoqda (adminsiz, tools\go)...
  powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'https://go.dev/dl/go%GO_VER%.windows-amd64.zip' -OutFile '%TOOLS%\go.zip' -UseBasicParsing; Expand-Archive -Path '%TOOLS%\go.zip' -DestinationPath '%TOOLS%' -Force } catch { exit 1 }"
  if exist "%TOOLS%\go\bin\go.exe" set "GO_EXE=%TOOLS%\go\bin\go.exe"
)
if not defined GO_EXE (
  echo [!] Go o'rnatib bo'lmadi. Internet aloqasini tekshiring yoki https://go.dev/dl/ dan qo'lda o'rnating.
  pause
  exit /b 1
)
"%GO_EXE%" version || (echo [!] Go ishga tushmadi. & pause & exit /b 1)

REM ================= NODE =================
set "NODE_EXE="
set "NPM_CMD="
where node >nul 2>nul && set "NODE_EXE=node"
where npm >nul 2>nul && set "NPM_CMD=npm"
if not defined NODE_EXE (
  echo [*] Node topilmadi — o'rnatishga harakat qilinmoqda...
  where winget >nul 2>nul && (
    echo [1/4] winget orqali Node o'rnatilmoqda...
    winget install --id OpenJS.NodeJS.LTS -e --accept-source-agreements --accept-package-agreements >nul 2>&1
    where node >nul 2>nul && set "NODE_EXE=node"
    where npm >nul 2>nul && set "NPM_CMD=npm"
  )
)
if not defined NODE_EXE (
  where choco >nul 2>nul && (
    echo [2/4] Chocolatey orqali Node o'rnatilmoqda...
    choco install nodejs-lts -y >nul 2>&1
    where node >nul 2>nul && set "NODE_EXE=node"
    where npm >nul 2>nul && set "NPM_CMD=npm"
  )
)
if not defined NODE_EXE (
  where scoop >nul 2>nul && (
    echo [3/4] Scoop orqali Node o'rnatilmoqda...
    scoop install nodejs-lts >nul 2>&1
    where node >nul 2>nul && set "NODE_EXE=node"
    where npm >nul 2>nul && set "NPM_CMD=npm"
  )
)
if not defined NODE_EXE (
  echo [4/4] Rasmiy saytdan portable Node yuklanmoqda (adminsiz, tools\node)...
  powershell -NoProfile -Command "try { Invoke-WebRequest -Uri 'https://nodejs.org/dist/%NODE_VER%/node-%NODE_VER%-win-x64.zip' -OutFile '%TOOLS%\node.zip' -UseBasicParsing; Expand-Archive -Path '%TOOLS%\node.zip' -DestinationPath '%TOOLS%' -Force } catch { exit 1 }"
  if exist "%TOOLS%\node-%NODE_VER%-win-x64\node.exe" (
    set "NODE_EXE=%TOOLS%\node-%NODE_VER%-win-x64\node.exe"
    set "NPM_CMD=%TOOLS%\node-%NODE_VER%-win-x64\npm.cmd"
  )
)
if not defined NODE_EXE (
  echo [!] Node o'rnatib bo'lmadi. Internet aloqasini tekshiring yoki https://nodejs.org/ dan qo'lda o'rnating.
  pause
  exit /b 1
)
"%NODE_EXE%" --version || (echo [!] Node ishga tushmadi. & pause & exit /b 1)

REM ================= BUILD =================
echo [*] Frontend yig'ilmoqda (Vite + React + TS)...
cd frontend
call "%NPM_CMD%" install
if %errorlevel% neq 0 (echo [!] npm install xatoligi. & pause & exit /b 1)
call "%NPM_CMD%" run build
if %errorlevel% neq 0 (echo [!] Frontend build xatoligi. & pause & exit /b 1)
cd ..

echo [*] Frontend Go binary ichiga ko'chirilmoqda...
if not exist "backend-go\frontend\dist" mkdir "backend-go\frontend\dist"
xcopy /E /Y /Q "frontend\dist\*" "backend-go\frontend\dist\" >nul

echo [*] RUN-SERVER.exe yig'ilmoqda (Go)...
cd backend-go
"%GO_EXE%" mod tidy
if %errorlevel% neq 0 (echo [!] go mod tidy xatoligi. & pause & exit /b 1)
set CGO_ENABLED=0
"%GO_EXE%" build -trimpath -ldflags "-s -w" -o "..\dist\RUN-SERVER.exe" .
if %errorlevel% neq 0 (echo [!] Go build xatoligi. & pause & exit /b 1)
cd ..

echo.
echo [+] Tayyor: dist\RUN-SERVER.exe
echo     Uni administrator sifatida ishga tushiring (80-port uchun).
pause
