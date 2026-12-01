# Registra una tarea programada de Windows que ejecuta el flujo diario de martes a sábado a las 08:30
# (hora de Madrid ~ 02:30 en Nueva York): todos los datos de la sesión anterior ya están publicados
# (Cboe publica el VIX después de las 17:30 ET) y aún no ha abierto la siguiente sesión. Ejecutar manualmente en PowerShell:
#     powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
# Para eliminarla:  Unregister-ScheduledTask -TaskName "SP500-Predictor-Daily" -Confirm:$false
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project ".venv\Scripts\python.exe"
$action = New-ScheduledTaskAction -Execute $python -Argument "-m scripts.run_daily" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Tuesday, Wednesday, Thursday, Friday, Saturday -At 08:30
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "SP500-Predictor-Daily" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Flujo diario del sistema predictivo del S&P 500" -Force
Write-Host "Tarea 'SP500-Predictor-Daily' registrada. Logs en $project\logs\pipeline.log"
