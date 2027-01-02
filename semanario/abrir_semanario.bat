@echo off
rem =========================================================
rem  ATENAS - lanzador del periodico
rem  1. Intenta abrir la edicion de la nube (la de todos los dias)
rem  2. Si no hay internet, abre la ultima copia local
rem  Ventana tipo "aplicacion" (sin barras del navegador).
rem =========================================================
setlocal enabledelayedexpansion

set "SITIO=https://blamanexd.github.io/Atenas/"
set "CARPETA=%~dp0..\resumenes"
set "ULTIMA="

rem Buscar el archivo .html mas reciente de la carpeta resumenes (respaldo)
for /f "delims=" %%F in ('dir /b /o-d "%CARPETA%\*.html" 2^>nul') do (
    if not defined ULTIMA set "ULTIMA=%CARPETA%\%%F"
)

rem ¿Hay internet? (prueba rapida al sitio de Atenas)
set "URL=%SITIO%"
ping -n 1 -w 2000 blamanexd.github.io >nul 2>nul
if errorlevel 1 (
    if defined ULTIMA (
        set "RUTA=%ULTIMA:\=/%"
        set "URL=file:///%RUTA%"
    ) else (
        msg * /TIME:60 "Sin internet y sin ediciones locales de Atenas."
        exit /b 1
    )
)

rem Intentar Edge en modo aplicacion (ventana limpia, sin navegador)
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" (
    start "" "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" --app="!URL!"
    exit /b 0
)
if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" (
    start "" "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" --app="!URL!"
    exit /b 0
)
where msedge >nul 2>nul
if %errorlevel%==0 (
    start "" msedge --app="!URL!"
    exit /b 0
)

rem Respaldo: abrir con el navegador predeterminado
start "" "!URL!"
exit /b 0
