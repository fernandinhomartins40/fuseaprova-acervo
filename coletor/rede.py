"""Cliente HTTP do coletor, com a postura do plano de expansão.

- User-Agent identificado (`FuseAprovaColetor/1.0`).
- No máximo 1 requisição a cada 2 s por domínio (inclusive robots.txt e redirecionamentos);
  um `Crawl-delay` maior no robots.txt é respeitado.
- robots.txt lido uma vez por origem (cache) e respeitado em cada salto de redirecionamento.
- Captcha, desafio anti-robô (Cloudflare etc.) ou login -> `ErroBloqueio`. O coletor NUNCA contorna.
- Erro temporário (429, 5xx, queda de conexão) -> nova tentativa com espera crescente.
- Recusa do proxy do ambiente (ex.: sandbox do agente) -> `ErroRede(ambiente=True)`: isso é limite
  do ambiente, não do site, e nunca deve virar `bloqueada` em bancas.json.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Callable
from urllib.parse import unquote, urljoin, urlsplit

USER_AGENT = 'FuseAprovaColetor/1.0 (+https://github.com/fernandinhomartins40/fuseaprova-acervo)'
INTERVALO_PADRAO = 2.0
MAX_REDIRECIONAMENTOS = 5
MAX_BYTES = 80 * 1024 * 1024


# ----------------------------------------------------------------- erros

class ErroColeta(Exception):
    """Base dos erros do coletor."""

    #: O erro mostra que o SITE recusa o coletor (marca a banca como bloqueada).
    bloqueante = False


class ErroBloqueio(ErroColeta):
    bloqueante = True

    def __init__(self, url: str, tipo: str, detalhe: str):
        self.url, self.tipo, self.detalhe = url, tipo, detalhe
        oque = {'login': 'pede login', 'captcha': 'pede um captcha'}.get(tipo, 'apresentou um desafio anti-robô')
        super().__init__(f'A página {url} {oque} ({detalhe}). O coletor não contorna captcha nem login.')


class ErroRobots(ErroColeta):
    def __init__(self, url: str, motivo: str):
        self.url, self.motivo = url, motivo
        super().__init__(f'O robots.txt não permite buscar {url} ({motivo}). Nada foi baixado.')


class ErroHttp(ErroColeta):
    def __init__(self, url: str, status: int):
        self.url, self.status = url, status
        super().__init__(f'O servidor respondeu HTTP {status} para {url}.')

    @property
    def bloqueante(self):  # type: ignore[override]
        return self.status in (401, 403)


class ErroRede(ErroColeta):
    def __init__(self, url: str, motivo: str, ambiente: bool = False):
        self.url, self.motivo, self.ambiente = url, motivo, ambiente
        quem = 'o proxy deste ambiente recusou a conexão' if ambiente else motivo
        super().__init__(f'Falha de rede em {url}: {quem}.')


# ----------------------------------------------------------------- bloqueio

def detectar_bloqueio_html(html: str):
    """(tipo, detalhe) quando o HTML é captcha, desafio de CDN ou formulário de login; senão None."""
    h = html or ''
    if re.search(r'cf-turnstile|challenges\.cloudflare\.com/turnstile', h):
        return ('captcha', 'Cloudflare Turnstile')
    if re.search(r'class=["\'][^"\']*g-recaptcha|www\.google\.com/recaptcha/', h):
        return ('captcha', 'reCAPTCHA')
    if re.search(r'class=["\'][^"\']*h-captcha|hcaptcha\.com/1/api\.js', h):
        return ('captcha', 'hCaptcha')
    if re.search(r'awsWafCookieDomainList|AwsWafIntegration|awswaf\.com', h):
        return ('desafio', 'desafio do AWS WAF')
    titulo = re.search(r'<title[^>]*>(.*?)</title>', h, re.I | re.S)
    if (titulo and re.match(r'\s*(Just a moment|Attention Required|Um momento)', titulo.group(1), re.I)) \
            or re.search(r'cf-chl-|cf_chl_opt|__cf_chl_', h):
        return ('desafio', 'desafio do Cloudflare')
    if re.search(r'<input[^>]+type=["\']?password', h, re.I):
        return ('login', 'formulário com senha')
    return None


def detectar_bloqueio_resposta(status: int, cabecalhos: dict, url: str):
    if (cabecalhos.get('cf-mitigated') or '').lower() == 'challenge':
        return ('desafio', 'cf-mitigated: challenge')
    if status == 401 or cabecalhos.get('www-authenticate'):
        return ('login', f'HTTP {status} com autenticação')
    caminho = urlsplit(url).path
    if re.search(r'/(login|entrar|acesso|signin|auth)(/|$)', caminho, re.I):
        return ('login', f'redirecionou para {caminho}')
    return None


# ----------------------------------------------------------------- robots.txt (RFC 9309)

@dataclass
class Grupo:
    agentes: list = field(default_factory=list)
    regras: list = field(default_factory=list)  # [(permitir, padrao)]
    crawl_delay: float | None = None


def normalizar_caminho(caminho: str) -> str:
    """Decodifica %XX de caracteres não reservados e codifica o que não é ASCII."""
    saida, i = [], 0
    while i < len(caminho):
        c = caminho[i]
        if c == '%' and re.fullmatch(r'[0-9A-Fa-f]{2}', caminho[i + 1:i + 3]):
            ch = chr(int(caminho[i + 1:i + 3], 16))
            saida.append(ch if re.fullmatch(r'[A-Za-z0-9\-._~]', ch) else '%' + caminho[i + 1:i + 3].upper())
            i += 3
            continue
        if ord(c) > 0x7e or c == ' ':
            saida.append(''.join(f'%{b:02X}' for b in c.encode('utf-8')))
        else:
            saida.append(c)
        i += 1
    return ''.join(saida)


def parse_robots(conteudo: str) -> list:
    grupos: list[Grupo] = []
    atual, ultima_agente = None, False
    for bruta in re.split(r'\r\n|\r|\n', (conteudo or '').lstrip('﻿')):
        linha = re.sub(r'#.*$', '', bruta).strip()
        if ':' not in linha:
            continue
        k, v = linha.split(':', 1)
        k, v = k.strip().lower(), v.strip()
        if k == 'user-agent':
            if atual is None or not ultima_agente:
                atual = Grupo()
                grupos.append(atual)
            atual.agentes.append(v.lower())
            ultima_agente = True
            continue
        ultima_agente = False
        if atual is None:
            continue
        if k in ('allow', 'disallow') and v:
            atual.regras.append((k == 'allow', normalizar_caminho(v)))
        elif k == 'crawl-delay':
            try:
                atual.crawl_delay = max(0.0, float(v.replace(',', '.')))
            except ValueError:
                pass
    return grupos


def token_do_agente(ua: str) -> str:
    m = re.match(r'[A-Za-z0-9_-]+', ua.strip())
    return (m.group(0) if m else ua).lower()


def grupos_do_agente(grupos: list, ua: str) -> list:
    token = token_do_agente(ua)
    proprios = [g for g in grupos if any(a != '*' and a == token for a in g.agentes)]
    return proprios or [g for g in grupos if '*' in g.agentes]


def _regex(padrao: str):
    fim = padrao.endswith('$')
    corpo = '.*'.join(re.escape(p) for p in (padrao[:-1] if fim else padrao).split('*'))
    return re.compile('^' + corpo + ('$' if fim else ''))


def robots_permite(grupos: list, ua: str, url: str) -> bool:
    partes = urlsplit(url)
    if partes.path == '/robots.txt':
        return True
    alvo = normalizar_caminho((partes.path or '/') + (('?' + partes.query) if partes.query else ''))
    melhor = None
    for g in grupos_do_agente(grupos, ua):
        for permitir, padrao in g.regras:
            if not _regex(padrao).match(alvo):
                continue
            if melhor is None or len(padrao) > len(melhor[1]) or (len(padrao) == len(melhor[1]) and permitir and not melhor[0]):
                melhor = (permitir, padrao)
    return melhor[0] if melhor else True


def crawl_delay(grupos: list, ua: str) -> float:
    atrasos = [g.crawl_delay for g in grupos_do_agente(grupos, ua) if g.crawl_delay is not None]
    return max(atrasos) if atrasos else 0.0


@dataclass
class SituacaoRobots:
    tipo: str  # 'regras' | 'liberado' | 'bloqueado'
    grupos: list = field(default_factory=list)
    motivo: str = ''


def situacao_pela_resposta(status: int, corpo: str) -> SituacaoRobots:
    if 200 <= status < 300:
        return SituacaoRobots('regras', parse_robots(corpo))
    if 400 <= status < 500:
        return SituacaoRobots('liberado')
    return SituacaoRobots('bloqueado', motivo=f'robots.txt respondeu HTTP {status}')


# ----------------------------------------------------------------- limitador

def servidor(host: str) -> str:
    """Subdomínios contam juntos no ritmo: a FEPESE tem um por concurso, todos na mesma máquina."""
    return '.'.join(host.split('.')[-3:])


class Limitador:
    """Uma requisição a cada `intervalo` segundos por host (ou o Crawl-delay, se maior)."""

    def __init__(self, intervalo=INTERVALO_PADRAO, relogio=time.monotonic, dormir=time.sleep):
        self.intervalo, self.relogio, self.dormir = intervalo, relogio, dormir
        self.ultimo: dict[str, float] = {}
        self.minimo: dict[str, float] = {}

    def definir_minimo(self, host: str, segundos: float):
        self.minimo[host] = max(self.minimo.get(host, 0.0), segundos)

    def aguardar(self, host: str):
        espera = max(self.intervalo, self.minimo.get(host, 0.0))
        agora = self.relogio()
        if host in self.ultimo:
            falta = self.ultimo[host] + espera - agora
            if falta > 0:
                self.dormir(falta)
                agora = self.relogio()
        self.ultimo[host] = agora


# ----------------------------------------------------------------- transporte

@dataclass
class Resposta:
    url: str
    status: int
    cabecalhos: dict
    conteudo: bytes

    @property
    def tipo(self) -> str:
        return self.cabecalhos.get('content-type', '')

    @property
    def texto(self) -> str:
        m = re.search(r'charset=([^;\s]+)', self.tipo, re.I)
        charset = (m.group(1).strip('"') if m else '') or 'utf-8'
        try:
            return self.conteudo.decode(charset)
        except (LookupError, UnicodeDecodeError):
            # Site antigo em iso-8859-1 sem avisar no cabeçalho (FEPESE).
            return self.conteudo.decode('cp1252', errors='replace')


Transporte = Callable[[str, dict, float, int], Resposta]


def transporte_requests(url: str, cabecalhos: dict, timeout: float, max_bytes: int) -> Resposta:
    """GET sem seguir redirecionamentos (o cliente segue um a um, checando o robots)."""
    import requests

    try:
        r = requests.get(url, headers=cabecalhos, timeout=timeout, allow_redirects=False, stream=True)
    except requests.exceptions.ProxyError as e:
        raise ErroRede(url, str(e), ambiente=True) from e
    except requests.exceptions.RequestException as e:
        raise ErroRede(url, f'{type(e).__name__}: {e}') from e
    partes, total = [], 0
    try:
        for parte in r.iter_content(64 * 1024):
            total += len(parte)
            if total > max_bytes:
                raise ErroColeta(f'O arquivo {url} passa de {max_bytes // (1024 * 1024)} MB.')
            partes.append(parte)
    except requests.exceptions.RequestException as e:
        raise ErroRede(url, f'{type(e).__name__}: {e}') from e
    finally:
        r.close()
    return Resposta(url, r.status_code, {k.lower(): v for k, v in r.headers.items()}, b''.join(partes))


# ----------------------------------------------------------------- cliente

RETENTAVEIS = {429, 500, 502, 503, 504}


class Cliente:
    def __init__(self, user_agent: str = USER_AGENT, intervalo: float = INTERVALO_PADRAO,
                 transporte: Transporte | None = None, relogio=time.monotonic, dormir=time.sleep,
                 timeout: float = 60.0, max_bytes: int = MAX_BYTES, tentativas: int = 3,
                 espera_base: float = 5.0, log: Callable[[str], None] | None = None):
        if not user_agent.strip():
            raise ValueError('Defina um User-Agent identificado para o coletor.')
        self.ua = user_agent
        self.transporte = transporte or transporte_requests
        self.limitador = Limitador(intervalo, relogio, dormir)
        self.dormir = dormir
        self.timeout, self.max_bytes = timeout, max_bytes
        self.tentativas, self.espera_base = tentativas, espera_base
        self.log = log or (lambda m: None)
        self.robots: dict[str, SituacaoRobots] = {}
        self.requisicoes = 0

    # --- requisição crua (limitador + retry), sem robots
    def _bruto(self, url: str, aceitar: str) -> Resposta:
        cab = {'User-Agent': self.ua, 'Accept': aceitar, 'Accept-Language': 'pt-BR,pt;q=0.9'}
        host = urlsplit(url).netloc
        ultima = None
        for tentativa in range(self.tentativas):
            self.limitador.aguardar(servidor(host))
            self.requisicoes += 1
            try:
                r = self.transporte(url, cab, self.timeout, self.max_bytes)
            except ErroRede as e:
                if e.ambiente:
                    raise
                ultima = e
            else:
                if r.status not in RETENTAVEIS:
                    return r
                ultima = r
            if tentativa + 1 < self.tentativas:
                espera = self.espera_base * (3 ** tentativa)
                if isinstance(ultima, Resposta):
                    ra = ultima.cabecalhos.get('retry-after', '')
                    if ra.isdigit():
                        espera = min(max(espera, float(ra)), 120.0)
                self.log(f'tentativa {tentativa + 1} falhou em {url}; nova tentativa em {espera:.0f} s')
                self.dormir(espera)
        if isinstance(ultima, Resposta):
            return ultima
        raise ultima  # type: ignore[misc]

    # --- robots.txt
    def situacao_robots(self, url: str) -> SituacaoRobots:
        p = urlsplit(url)
        origem = f'{p.scheme}://{p.netloc}'
        if origem in self.robots:
            return self.robots[origem]
        atual = origem + '/robots.txt'
        try:
            r = self._bruto(atual, 'text/plain,*/*')
            saltos = 0
            while 300 <= r.status < 400 and saltos < MAX_REDIRECIONAMENTOS and r.cabecalhos.get('location'):
                atual = urljoin(atual, r.cabecalhos['location'])
                r = self._bruto(atual, 'text/plain,*/*')
                saltos += 1
            s = situacao_pela_resposta(r.status, r.texto)
            if s.tipo == 'regras':
                atraso = crawl_delay(s.grupos, self.ua)
                if atraso:
                    self.limitador.definir_minimo(servidor(p.netloc), atraso)
        except ErroRede as e:
            if e.ambiente:
                raise
            s = SituacaoRobots('bloqueado', motivo=f'não foi possível ler o robots.txt ({e.motivo})')
        self.log(f'robots.txt de {origem}: {s.tipo}')
        self.robots[origem] = s
        return s

    def pode_buscar(self, url: str) -> bool:
        if urlsplit(url).path == '/robots.txt':
            return True
        s = self.situacao_robots(url)
        if s.tipo == 'liberado':
            return True
        if s.tipo == 'bloqueado':
            return False
        return robots_permite(s.grupos, self.ua, url)

    # --- GET com robots em cada salto
    def _obter(self, url: str, aceitar: str) -> Resposta:
        atual = url
        for _ in range(MAX_REDIRECIONAMENTOS + 1):
            if not self.pode_buscar(atual):
                s = self.situacao_robots(atual)
                raise ErroRobots(atual, s.motivo or 'Disallow')
            self.log(f'GET {atual}')
            r = self._bruto(atual, aceitar)
            b = detectar_bloqueio_resposta(r.status, r.cabecalhos, atual)
            if b:
                raise ErroBloqueio(atual, *b)
            if 300 <= r.status < 400:
                destino = r.cabecalhos.get('location')
                if not destino:
                    raise ErroHttp(atual, r.status)
                atual = urljoin(atual, destino)
                continue
            if r.status == 202 and not r.conteudo.strip():
                raise ErroBloqueio(atual, 'desafio', 'HTTP 202 sem conteúdo')
            if not 200 <= r.status < 300:
                b = detectar_bloqueio_html(r.texto) if r.conteudo else None
                if b:
                    raise ErroBloqueio(atual, *b)
                raise ErroHttp(atual, r.status)
            r.url = atual
            return r
        raise ErroColeta(f'Redirecionamentos demais a partir de {url}.')

    def obter_texto(self, url: str, permitir_bloqueio: bool = False) -> Resposta:
        r = self._obter(url, 'text/html,application/xhtml+xml,*/*;q=0.8')
        if not permitir_bloqueio:
            b = detectar_bloqueio_html(r.texto)
            if b:
                raise ErroBloqueio(r.url, *b)
        return r

    def obter_binario(self, url: str) -> Resposta:
        r = self._obter(url, 'application/pdf,*/*;q=0.8')
        if 'html' in r.tipo.lower() or r.conteudo[:200].lstrip().lower().startswith((b'<!doctype', b'<html')):
            b = detectar_bloqueio_html(r.texto)
            if b:
                raise ErroBloqueio(r.url, *b)
        return r


def nome_do_arquivo(url: str) -> str:
    return unquote(urlsplit(url).path.rsplit('/', 1)[-1])
