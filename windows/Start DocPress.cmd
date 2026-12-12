@echo off
setlocal
set "PATH=%~dp0;%PATH%"
set "work=%TEMP%\DocPress-%RANDOM%-%RANDOM%"
mkdir "%work%" || goto fail
cd /d "%work%" || goto fail
echo DocPress - Sample chapter / Capitulo de ejemplo
copy /y "%~dp0example\*" . >nul || goto fail
docpress setup >nul || goto fail
cli-craft app validate --manifest docpress.json --json >nul || goto fail
echo {"source":"chapter.md"}| cli-craft app run --manifest docpress.json --command init --stdin --json >nul || goto fail
echo {"plan":"plan.json"}| cli-craft app run --manifest docpress.json --command apply --stdin --json >nul || goto fail
echo {"review":"review.json"}| cli-craft app run --manifest docpress.json --command review-submit --stdin --json >nul || goto fail
docpress export-md --output short.md >nul || goto fail
echo.
type chapter.md
echo.
type short.md
echo.
echo 14 words to 9 / De 14 palabras a 9
echo "%work%"
if "%~1"=="--test" exit /b 0
echo.
echo Next, open START.txt to set up your agent.
echo Para configurar tu agente, abri START.txt.
start "" notepad.exe "%~dp0START.txt"
pause
exit /b 0
:fail
echo DocPress could not run the sample. / No se pudo ejecutar el ejemplo.
if not "%~1"=="--test" pause
exit /b 1
