@echo off
cd /d "%~dp0"
start "" http://localhost:8019
python server.py
