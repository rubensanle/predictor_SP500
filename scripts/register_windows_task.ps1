# Registra la tarea programada de Windows "SP500-Predictor-Daily":
#   - lunes a viernes a las 11:30 (hora local, Madrid ~ 05:30 en Nueva York): los datos de la sesión anterior
#     ya están publicados (Cboe publica el VIX después de las 17:30 ET), ya han cerrado Tokio, Sídney y Seúl
#     (sesión asiática usada por el modelo a 1 sesión) y aún no ha abierto la siguiente sesión de Nueva York.
#     El lunes procesa el cierre del viernes.
#   - ejecuta el flujo diario y, si SP500_PUBLISH=1 en .env, publica los artefactos para la app desplegada.
#   - despierta el equipo si está en suspensión (WakeToRun; requiere que el plan de energía permita los
#     temporizadores de reactivación) y, si estaba apagado, se ejecuta en cuanto esté disponible.
# Uso:      powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
# Eliminar: Unregister-ScheduledTask -TaskName "SP500-Predictor-Daily" -Confirm:$false
$project = Split-Path -Parent $PSScriptRoot
# pythonw.exe: sin ventana de consola (cerrarla mataba el proceso a mitad de ejecución). La salida va a
# logs\scheduled_daily.out y logs\pipeline.log.
$python = Join-Path $project ".venv\Scripts\pythonw.exe"
$action = New-ScheduledTaskAction -Execute $python -Argument "-m scripts.scheduled_daily" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 11:30
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName "SP500-Predictor-Daily" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Flujo diario del sistema predictivo del S&P 500 (datos, predicciones, publicación)" -Force
Write-Host "Tarea 'SP500-Predictor-Daily' registrada. Logs en $project\logs\pipeline.log"
