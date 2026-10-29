@echo off
chcp 65001 >nul
title Watergarden - Sincronizzazione Dati da Excel

echo ============================================================
echo   WATERGARDEN MANAGEMENT SARL - SINCRONIZZAZIONE DATI
echo ============================================================
echo.
echo Lettura del file Excel aggiornato:
echo uploads\Documenti\Estratti Banche\Estratti bancari.xlsx
echo (Fogli: Olkypro Watergarden, Revolut, DataBase)
echo.

python sync_excel.py

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ============================================================
    echo [SUCCESSO] I dati dell'app sono stati aggiornati con successo!
    echo Ora puoi aprire l'app o ricaricare la pagina (tasto F5 o "Actualiser").
    echo ============================================================
) else (
    echo.
    echo ============================================================
    echo [ATTENZIONE] Si e' verificato un problema durante la sincronizzazione.
    echo Verifica che Python sia installato e che il file Excel non sia bloccato.
    echo ============================================================
)

echo.
pause
