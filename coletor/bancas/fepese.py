"""FEPESE (fepese.org.br). Lido em 16/12/2026:
- a página inicial tem reCAPTCHA (formulário), mas a lista oficial de concursos é aberta na API do WordPress
  (/wp-json/wp/v2/concurso, ~530 desde 2006), com o link do site de cada concurso (<nome>.fepese.org.br);
- cada site traz na capa os links "Provas e Gabarito Provisório" (?go=provas...) e "Gabarito Definitivo";
- a página de provas tem 1 PDF por cargo (?go=download&...&arquivo=S1.pdf), sem captcha nem login.
Configuração (`coleta`): max_certames por rodada (padrão 60), ano_minimo (padrão 2021).
"""
import datetime
import json
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

import acervo
from rede import ErroColeta
from texto import limpar_espacos

API = 'https://fepese.org.br/wp-json/wp/v2/concurso?per_page=100&_fields=id,date,title,content,acf&page='
RE_SITE = re.compile(r'https?://([0-9a-z-]+)\.fepese\.org\.br', re.I)
FORA = {'www', 'ssl', 'transparencia', 'fiscais', 'inteligencia', 'capacitacao', 'concursos', 'staging', 'novosite'}


def sites_da_lista(registros: list) -> list:
    """[{id, nome, ano, url}] de cada site de concurso citado na lista oficial, na ordem dela (mais novo primeiro)."""
    achados = {}
    for r in registros:
        nome = limpar_espacos(BeautifulSoup(r['title']['rendered'], 'html.parser').get_text())
        m = re.search(r'\b(20\d\d)\b', nome)
        links = str((r.get('acf') or {}).get('link_hotsite') or '') + ' ' + r['content']['rendered']
        for sub in RE_SITE.findall(links):
            sub = sub.lower()
            if sub not in FORA:
                achados.setdefault(sub, {'id': f'fepese-{sub}', 'nome': nome, 'ano': int(m.group(1) if m else r['date'][:4]),
                                         'url': f'https://{sub}.fepese.org.br/'})
    return list(achados.values())


def _links(html: str, base: str):
    for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True):
        # Alguns links usam http://, que o servidor recusa com 403; o mesmo endereço em https abre.
        yield re.sub(r'^http://(?=[0-9a-z-]+\.fepese\.org\.br)', 'https://', urljoin(base, a['href'].strip())), limpar_espacos(a.get_text(' '))


def _arquivo(url: str) -> str:
    return (parse_qs(urlsplit(url).query).get('arquivo') or [''])[0]


def paginas_de_provas(html: str, base: str) -> list:
    host = urlsplit(base).netloc
    return list(dict.fromkeys(u for u, _ in _links(html, base)
                              if urlsplit(u).netloc == host and re.search(r'[?&]go=provas', u)))


def definitivos(html: str, base: str) -> list:
    return [{'tipo': 'gabarito_definitivo', 'titulo': t, 'url': u} for u, t in _links(html, base)
            if re.match(r'(?:Retifica\S+ d[eo] )?Gabarito Definitivo', t, re.I) and _arquivo(u).lower().endswith('.pdf')]


def cadernos(html: str, base: str) -> list:
    """Um caderno por PDF; o cargo é o texto do primeiro link que não seja só "Caderno de Prova (S1)"."""
    achados: dict[str, dict] = {}
    for u, t in _links(html, base):
        nome = _arquivo(u)
        if not nome.lower().endswith('.pdf') or re.search(r'gabarito|recurso|resultado|edital|padr[ãa]o', f'{nome} {t}', re.I):
            continue
        cargo = '' if re.match(r'Caderno de Prova', t, re.I) else re.sub(r'\s*\([A-Z]{1,3}\d{1,3}\)$', '', t)
        d = achados.setdefault(u, {'tipo': 'caderno', 'titulo': t, 'url': u, 'cargo': cargo})
        d['cargo'] = d['cargo'] or cargo
    return list(achados.values())


def lista_oficial(cliente) -> list:
    registros, pagina = [], 1
    while True:
        parte = json.loads(cliente.obter_texto(f'{API}{pagina}').texto)
        registros += parte
        if len(parte) < 100:
            return registros
        pagina += 1


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    maximo, ano_minimo = int(config.get('max_certames', 60)), int(config.get('ano_minimo', 2021))
    hoje = acervo.hoje()
    lidos = {c['id']: c for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])}

    def pronto(s):  # com definitivo (ou de ano passado) não muda mais; os outros são relidos uma vez por dia
        c = lidos.get(s['id'])
        return c and (c.get('lidoEm') == hoje or c['ano'] < datetime.date.today().year
                      or any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos']))

    certames = []
    for s in sites_da_lista(lista_oficial(cliente)):
        if len(certames) >= maximo:
            break
        if s['ano'] < ano_minimo or pronto(s):
            continue
        docs = []
        try:
            capa = cliente.obter_texto(s['url'])
            docs = definitivos(capa.texto, capa.url)
            for u in paginas_de_provas(capa.texto, capa.url):
                r = cliente.obter_texto(u)
                docs += cadernos(r.texto, r.url)
        except ErroColeta as e:
            log(f'fepese: {s["id"]} falhou ({e})')  # fica para a próxima rodada; não para os outros
            continue
        docs = list({d['url']: d for d in docs}.values())
        certames.append({'id': s['id'], 'nome': s['nome'], 'orgao': re.sub(r'^20\d\d\s*[–-]\s*', '', s['nome']).split(' – ')[0],
                         'uf': 'SC', 'ano': s['ano'], 'urlPagina': s['url'], 'lidoEm': hoje, 'documentos': docs})
    log(f'fepese: {len(certames)} concursos lidos, {sum(any(d["tipo"] == "caderno" for d in c["documentos"]) for c in certames)} com caderno')
    return certames
