# Coleta pelo PC do dono das bancas marcadas "so_local" em bancas.json (os sites recusam as
# maquinas do GitHub, mas abrem do PC). Decisao do dono em 15/12/2026.
# O coletor continua respeitando robots.txt e rate limit e para se aparecer captcha ou login.
# Roda no Agendador de Tarefas a cada 30 min (ferramentas/agendar-coleta-local.ps1).
# Usa um clone so para isto: a cada rodada ele volta para origin/main (apaga mudancas locais).
# Continue: no PowerShell 5.1 a saida de erro de programa redirecionada vira excecao com Stop.
$ErrorActionPreference = 'Continue'
$raiz = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
Set-Location $raiz
$log = Join-Path $raiz 'cache\coleta-local.log'
New-Item -ItemType Directory -Force (Join-Path $raiz 'cache') | Out-Null
function Write-Log($t) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $t" | Tee-Object -FilePath $log -Append }

# Uma rodada de cada vez: a anterior pode levar mais de 30 min.
$trava = Join-Path $raiz 'cache\coleta-local.trava'
if ((Test-Path $trava) -and ((Get-Date) - (Get-Item $trava).LastWriteTime).TotalHours -lt 6) {
  Write-Log 'Outra rodada ainda esta rodando; saindo.'
  exit 0
}
New-Item -ItemType File -Force $trava | Out-Null
try {
  git fetch -q origin main
  git reset -q --hard origin/main
  $py = Join-Path $raiz '.venv\Scripts\python.exe'
  if (-not (Test-Path $py)) { python -m venv .venv }
  & $py -m pip install -q -r coletor/requirements.txt *>> $log
  $env:COLETOR_CACHE_DIR = 'C:\FuseDev\acervo-cache-pdfs'
  $env:PYTHONUTF8 = '1'
  # Leitor de prova escaneada (Tesseract) com o portugues em C:\FuseDev\tessdata.
  $env:PATH += ';C:\Program Files\Tesseract-OCR'
  $env:TESSDATA_PREFIX = 'C:\FuseDev\tessdata'
  $minutos = 40

  $tmp = Join-Path $env:TEMP ('coleta-local-' + (Get-Date -Format 'yyyyMMddHHmmss'))
  $partida = Join-Path $tmp 'partida'
  $res = Join-Path $tmp 'resultados'
  New-Item -ItemType Directory -Force $partida, $res | Out-Null
  foreach ($p in 'FILA.json', 'PARA-O-DONO.md', 'CUSTO.md') { Copy-Item $p $partida }

  $bancas = & $py -X utf8 -c "import json;print(' '.join(b['slug'] for b in json.load(open('bancas.json',encoding='utf-8'))['bancas'] if b.get('so_local')))"
  foreach ($b in ($bancas -split ' ' | Where-Object { $_ })) {
    Write-Log "== $b"
    # catalogar testa o site de novo (e tira a marca de bloqueada se ele abrir); depois baixa e extrai.
    & $py -X utf8 coletor/coletor.py catalogar --banca $b *>> $log
    if ($LASTEXITCODE -eq 0) {
      & $py -X utf8 coletor/coletor.py baixar --banca $b --minutos $minutos *>> $log
      & $py -X utf8 coletor/coletor.py extrair --banca $b --minutos $minutos *>> $log
    } else {
      Write-Log "$b recusou tambem do PC (codigo $LASTEXITCODE); fica bloqueada."
    }
    # Mesmo formato do workflow: o juntar.py so leva o que e desta banca.
    $d = Join-Path $res $b
    New-Item -ItemType Directory -Force (Join-Path $d 'catalogo') | Out-Null
    foreach ($p in 'FILA.json', 'bancas.json', 'PARA-O-DONO.md', 'CUSTO.md') { Copy-Item $p $d }
    if (Test-Path "catalogo\$b.json") { Copy-Item "catalogo\$b.json" (Join-Path $d 'catalogo') }
    foreach ($p in 'trabalho', 'figuras') {
      if (Test-Path "$p\$b") { New-Item -ItemType Directory -Force (Join-Path $d $p) | Out-Null; Copy-Item -Recurse "$p\$b" (Join-Path $d $p) }
    }
  }

  # Junta a partir da main de agora (o GitHub pode ter salvo no meio) e envia.
  for ($i = 1; $i -le 5; $i++) {
    git fetch -q origin main
    git reset -q --hard origin/main
    & $py -X utf8 coletor/juntar.py . $partida $res *>> $log
    foreach ($p in 'catalogo', 'FILA.json', 'trabalho', 'figuras', 'bancas.json', 'CUSTO.md', 'PARA-O-DONO.md') {
      if (Test-Path $p) { git add -A $p }
    }
    git reset -q -- '*.pdf'
    git diff --cached --quiet
    if ($LASTEXITCODE -eq 0) { Write-Log 'Nada novo.'; break }
    git -c user.name='coleta-acervo[pc]' -c user.email='coleta-pc@users.noreply.github.com' commit -q -m "chore(coleta): coleta do PC de $(Get-Date -Format 'yyyy-MM-dd HH:mm')"
    git push -q origin HEAD:main
    if ($LASTEXITCODE -eq 0) { Write-Log 'Enviado.'; break }
    Start-Sleep -Seconds 15
  }
  Remove-Item -Recurse -Force $tmp
} finally {
  Remove-Item -Force $trava -ErrorAction SilentlyContinue
}
