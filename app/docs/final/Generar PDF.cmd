@echo off
python "%~dp0generar_pdf.py" %*
if errorlevel 1 pause
