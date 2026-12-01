# Registra una tarea programada de Windows que ejecuta el flujo diario de lunes a viernes a las 23:30
# (hora local de Madrid ~ 17:30 en Nueva York). Ejecutar manualmente en PowerShell:
#     powershell -ExecutionPolicy Bypass -File scripts\register_windows_task.ps1
# Para eliminarla:  Unregister-ScheduledTask -TaskName "SP500-Predictor-Daily" -Confirm:$false
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project ".venv\Scripts\python.exe"
$action = New-ScheduledTaskAction -Execute $python -Argument "-m scripts.run_daily" -WorkingDirectory $project
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday -At 23:30
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "SP500-Predictor-Daily" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Flujo diario del sistema predictivo del S&P 500" -Force
Write-Host "Tarea 'SP500-Predictor-Daily' registrada. Logs en $project\logs\pipeline.log"
