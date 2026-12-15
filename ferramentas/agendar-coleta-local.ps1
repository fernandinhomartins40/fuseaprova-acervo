# Cria (ou atualiza) no Agendador de Tarefas do Windows a coleta pelo PC a cada 30 min.
# Roda so com o usuario logado e o PC ligado. Para parar: Unregister-ScheduledTask -TaskName 'Fuse Aprova - coleta do acervo'
$script = Join-Path $PSScriptRoot 'coletar-local.ps1'
$acao = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`""
$gatilho = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 30)
$opcoes = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 6)
Register-ScheduledTask -TaskName 'Fuse Aprova - coleta do acervo' -Action $acao -Trigger $gatilho -Settings $opcoes -Force | Out-Null
Write-Output 'Agendado: a cada 30 min.'
