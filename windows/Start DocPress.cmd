@echo off
setlocal
set "app=%~dp0"
set "PATH=%app%;%PATH%"
set "work=%TEMP%\DocPress-%RANDOM%-%RANDOM%"
mkdir "%work%" || goto fail
cd /d "%work%" || goto fail
echo DocPress - Sample chapter / Capitulo de ejemplo
if "%~1"=="--test" echo App folder "%app%"
"%app%docpress.exe" schema init >setup.log || goto fail
"%app%docpress.exe" init --source "%app%example\chapter.md" --dry-run >validate.log || goto fail
"%app%docpress.exe" init --source "%app%example\chapter.md" >init.log || goto fail
"%app%docpress.exe" apply --plan "%app%example\plan.json" >apply.log || goto fail
"%app%docpress.exe" review-submit --review "%app%example\review.json" >review.log || goto fail
"%app%docpress.exe" export-md --output short.md >export.log || goto fail
echo.
type "%app%example\chapter.md"
echo.
type short.md
echo.
echo 14 words to 9 / De 14 palabras a 9
echo "%work%"
if "%~1"=="--test" exit /b 0
echo.
echo Next, open START.txt to set up your agent.
echo Para configurar tu agente, abri START.txt.
start "" notepad.exe "%app%START.txt"
pause
exit /b 0
:fail
echo DocPress could not run the sample. / No se pudo ejecutar el ejemplo.
if exist setup.log type *.log
if not "%~1"=="--test" pause
exit /b 1
