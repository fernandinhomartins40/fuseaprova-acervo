"""FURB (concursos.furb.br), plataforma selecao.net.br com domínio próprio. Lido em 16/12/2026:
- a lista é montada por JavaScript, mas o sitemap.xml (citado no robots.txt) traz os ~450 certames
  em /concurso/<n>-<slug>;
- cada certame publica os cadernos num único .zip ("PROVAS"), com 1 PDF por cargo
  ("168-ADVOGADO-1-MATRIZ.pdf"), e o "GABARITO OFICIAL" (definitivo) com todos os cargos;
- anexos até meados de 2026 ficam em anexos.cdn.selecao.net.br, cujo robots.txt é "Disallow: /":
  o Cliente recusa (ErroRobots) e o certame fica sem caderno. Os novos ficam em anexos-r2 (liberado).
Cada PDF do zip vira um caderno com url "<zip>#<arquivo>", que `coletor.pdf_local` sabe abrir.
Configuração (`coleta`): max_certames (padrão 40), ano_minimo (padrão 2021).
"""
import io
import re
import zipfile

from bs4 import BeautifulSoup

import acervo
from bancas import generico, selecao_net
from rede import ErroColeta, ErroRobots
from texto import limpar_espacos

HOST = 'concursos.furb.br'


def certames_do_sitemap(xml: str) -> list:
    """[(numero, url)] do sitemap, do mais novo para o mais antigo."""
    achados = {n: u for u, n in re.findall(r'<loc>\s*(https?://[^<]*/concurso/(\d+)[^<]*?)\s*</loc>', xml)}
    return sorted(achados.items(), key=lambda kv: -int(kv[0]))


def cargo_do_arquivo(nome: str) -> str:
    """'168-ADVOGADO-1-MATRIZ.pdf' -> 'ADVOGADO'; 'TECNICO-EM-ENFERMAGEM.pdf' -> 'TECNICO EM ENFERMAGEM'."""
    base = re.sub(r'\.pdf$', '', nome.rsplit('/', 1)[-1], flags=re.I)
    base = re.sub(r'^\d+[-_ ]+', '', base)
    base = re.sub(r'([-_ ]+\d+)?[-_ ]+MATRIZ$', '', base, flags=re.I)
    return re.sub(r'[-_]+', ' ', base).strip()


def pdfs_do_zip(dados: bytes) -> list:
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        return [i.filename for i in z.infolist() if i.filename.lower().endswith('.pdf') and not i.is_dir()]


def zips_de_prova(html: str) -> dict:
    """{url do .zip: traz o gabarito oficial dentro?}. Só os de prova: há zips de recursos e de trabalhos de candidatos."""
    achados = {}
    for a in BeautifulSoup(html, 'html.parser').find_all('a', href=True):
        t = limpar_espacos(a.get_text(' '))
        if a['href'].lower().endswith('.zip') and re.search(r'\bPROVAS?\b', t, re.I) and not re.search(
                r'RECURSO|PARECER|DISCURSIVA|DID[ÁA]TICA|PR[ÁA]TIC|ARGUI|MEMORIAL|PLANO|T[ÍI]TULO', t, re.I):
            achados[a['href']] = bool(re.search(r'COM GABARITO OFICIAL', t, re.I))
    return achados


def certame_da_pagina(cliente, html: str, url: str, ident: str, log=print) -> dict:
    c = selecao_net.certame_da_pagina(html, url, ident, generico.titulo_da_pagina(html))
    # Fora do zip, só vale o PDF do host liberado que seja mesmo a prova (há "Horário da prova", "Sorteio..."),
    c['documentos'] = [d for d in c['documentos'] if d['tipo'] != 'caderno' or (
        'anexos.cdn.' not in d['url'] and re.match(r'(PROVA|CADERNO)', d['titulo'], re.I)
        and not re.search(r'DID[ÁA]TICA|PR[ÁA]TIC|ARGUI', d['titulo'], re.I))]
    for z, com_gabarito in zips_de_prova(html).items():
        try:
            membros = pdfs_do_zip(cliente.obter_binario(z).conteudo)
        except ErroRobots:
            continue  # anexos.cdn: robots proíbe
        except (ErroColeta, zipfile.BadZipFile) as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'furb: {ident} zip falhou ({e})')
            continue
        c['documentos'] += [{'tipo': 'caderno', 'titulo': f'PROVAS – {m}', 'url': f'{z}#{m}',
                             'cargo': cargo_do_arquivo(m)} for m in membros]
        if com_gabarito:  # a resposta oficial vem escrita em cada questão da própria prova
            c['documentos'] += [{'tipo': 'gabarito_definitivo', 'titulo': f'GABARITO OFICIAL – {m}', 'url': f'{z}#{m}',
                                 'cargo': cargo_do_arquivo(m)} for m in membros]
    return c


def catalogar(cliente, banca: dict, log=print, raiz=None) -> list:
    config = banca.get('coleta') or {}
    maximo, ano_minimo = int(config.get('max_certames', 40)), int(config.get('ano_minimo', 2021))
    # Sem o definitivo ainda: relê, porque ele sai semanas depois da prova.
    prontas = {c['id'] for c in (acervo.ler_catalogo(raiz, banca['slug']) if raiz else [])
               if any(d['tipo'] == 'gabarito_definitivo' for d in c['documentos'])}
    xml = cliente.obter_texto(f'https://{HOST}/sitemap.xml').texto
    certames = []
    for n, u in certames_do_sitemap(xml):
        ident = f'furb-{n}'
        if len(certames) >= maximo:
            break
        if ident in prontas:
            continue
        try:
            rp = cliente.obter_texto(u)
        except ErroColeta as e:
            if getattr(e, 'bloqueante', False):
                raise
            log(f'furb: {ident} falhou ({e})')
            continue
        c = certame_da_pagina(cliente, rp.texto, rp.url, ident, log)
        if c['ano'] and c['ano'] < ano_minimo:
            break  # sitemap do mais novo ao mais antigo
        if any(d['tipo'] == 'caderno' for d in c['documentos']):
            certames.append(c)
    log(f'furb: {len(certames)} certames com caderno')
    return certames
