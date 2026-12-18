@echo off
REM Inicia TrabajandoChicos en Windows (requiere haber hecho la instalacion del README)
cd /d %~dp0
call .venv\Scripts\activate
streamlit run app.py
