@echo off
rem =========================================================
rem  ATENAS - lanzador de la ultima edicion
rem  Abre el periodico en una ventana de tipo "aplicacion"
rem  (sin barras del navegador) usando Microsoft Edge.
rem =========================================================
setlocal enabledelayedexpansion

set "CARPETA=%~dp0..\resumenes"
set "ULTIMA="

rem Buscar el archivo .html mas reciente de la carpeta resumenes
for /f "delims=" %%F in ('dir /b /o-d "%CARPETA%\*.html" 2^>nul') do (
    if not defined ULTIMA set "ULTIMA=%CARPETA%\%%F"
)

if not defined ULTIMA (
    msg * /TIME:60 "Todavia no hay ediciones publicadas de Atenas."
    exit /b 1
)

rem Convertir ruta a direccion web local
set "RUTA=%ULTIMA:\=/%"
set "URL=file:///%RUTA%"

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
start "" "%ULTIMA%"
exit /b 0
