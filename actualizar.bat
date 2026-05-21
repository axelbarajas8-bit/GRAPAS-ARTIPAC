@echo off
echo ========================================
echo   ACTUALIZANDO SEMAFORO EN INTERNET...
echo ========================================
cd C:\Users\baraj\semaforo
git add .
git commit -m "actualizacion %date% %time%"
git push origin main
echo ========================================
echo   LISTO! La app se actualiza en 2 min.
echo ========================================
pause
