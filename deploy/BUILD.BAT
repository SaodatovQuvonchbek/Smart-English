@echo off
chcp 65001 >nul
REM Smart English — RUN-SERVER.exe yig'ish (Go + Vite/React/TS)
REM Ikki marta bosing: Go va Node tekshiriladi (yo'q bo'lsa winget orqali o'rnatiladi),
REM frontend yig'iladi, Go binary ichiga ko'miladi -> dist\RUN-SERVER.exe
setlocal
cd /d "%~dp0\.."

where go >nul 2>nul
if %errorlevel% neq 0 (
  echo [*] Go topilmadi — winget orqali o'rnatilmoqda...
  where winget >nul 2>nul
  if %errorlevel% neq 0 (
    echo [!] Go topilmadi va winget yo'q. https://go.dev/dl/ dan Go o'rnating, keyin qayta urining.
    pause
    exit /b 1
  )
  winget install --id GoLang.Go -e --accept-source-agreements --accept-package-agreements
  set "PATH=%PATH%;C:\Program Files\Go\bin"
)
go version || (echo [!] Go ishga tushmadi. & pause & exit /b 1)

where node >nul 2>nul
if %errorlevel% neq 0 (
  echo [*] Node topilmadi — winget orqali o'rnatilmoqda...
  winget install --id OpenJS.NodeJS.LTS -e --accept-source-agreements --accept-package-agreements
)
node --version || (echo [!] Node ishga tushmadi. & pause & exit /b 1)

echo [*] Frontend yig'ilmoqda (Vite + React + TS)...
cd frontend
call npm install
if %errorlevel% neq 0 (echo [!] npm install xatoligi. & pause & exit /b 1)
call npm run build
if %errorlevel% neq 0 (echo [!] Frontend build xatoligi. & pause & exit /b 1)
cd ..

echo [*] Frontend Go binary ichiga ko'chirilmoqda...
if not exist "backend-go\frontend\dist" mkdir "backend-go\frontend\dist"
xcopy /E /Y /Q "frontend\dist\*" "backend-go\frontend\dist\" >nul

echo [*] RUN-SERVER.exe yig'ilmoqda (Go)...
cd backend-go
call go mod tidy
if %errorlevel% neq 0 (echo [!] go mod tidy xatoligi. & pause & exit /b 1)
set CGO_ENABLED=0
call go build -trimpath -ldflags "-s -w" -o "..\dist\RUN-SERVER.exe" .
if %errorlevel% neq 0 (echo [!] Go build xatoligi. & pause & exit /b 1)
cd ..

echo.
echo [+] Tayyor: dist\RUN-SERVER.exe
echo     Uni administrator sifatida ishga tushiring (80-port uchun).
pause
