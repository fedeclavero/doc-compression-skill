@echo off
setlocal
set "PATH=%~dp0;%PATH%"
set "work=%TEMP%\DocPress-%RANDOM%-%RANDOM%"
mkdir "%work%" || goto fail
cd /d "%work%" || goto fail
echo DocPress - Sample chapter / Capitulo de ejemplo
copy /y "%~dp0example\chapter.md" "chapter.md" >nul || goto fail
copy /y "%~dp0example\plan.json" "plan.json" >nul || goto fail
copy /y "%~dp0example\review.json" "review.json" >nul || goto fail
docpress setup >setup.log || goto fail
cli-craft app validate --manifest docpress.json --json >validate.log || goto fail
docpress init --source chapter.md >init.log || goto fail
docpress apply --plan plan.json >apply.log || goto fail
docpress review-submit --review review.json >review.log || goto fail
docpress export-md --output short.md >export.log || goto fail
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
if exist "*.log" type *.log
if not "%~1"=="--test" pause
exit /b 1
