@echo off
REM Inicia TrabajandoChicos en Windows (requiere haber hecho la instalacion del README)
cd /d %~dp0
if exist .venv\Scripts\activate.bat (call .venv\Scripts\activate.bat) else (call venv\Scripts\activate.bat)
streamlit run app.py
