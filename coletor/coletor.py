"""Coletor de provas do Fuse Aprova.

Uso:
    python coletor/coletor.py catalogar --banca <slug>
    python coletor/coletor.py baixar    --banca <slug> [--limite N]
    python coletor/coletor.py extrair   --banca <slug> [--limite N]
    python coletor/coletor.py tudo      --banca <slug> [--limite N]
    python coletor/coletor.py pci       --banca <slug> [--paginas N]

Códigos de saída: 0 terminou (itens com problema vão para `revisao` com o motivo); 1 erro inesperado ou
de rede/ambiente (nada é marcado como bloqueado); 2 uso errado; 3 a banca bloqueou o coletor (captcha,
login, 401/403 ou robots.txt) e foi marcada `bloqueada` em bancas.json.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import os
import pathlib
import sys
import time
import traceback
import zipfile

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import acervo  # noqa: E402
import blocos  # noqa: E402
import extrair  # noqa: E402
import figuras  # noqa: E402
import gabarito  # noqa: E402
import lotes  # noqa: E402
import parear  # noqa: E402
import pdf  # noqa: E402
import pci  # noqa: E402
import provas_cebraspe  # noqa: E402
from bancas import adaptador  # noqa: E402
from texto import chave  # noqa: E402
from rede import Cliente, ErroBloqueio, ErroColeta, ErroHttp, ErroRede, ErroRobots  # noqa: E402

SAIDA_OK, SAIDA_ERRO, SAIDA_USO, SAIDA_BLOQUEIO = 0, 1, 2, 3


def respostas(texto_g: str, gab: dict, texto_c: str, cad: dict, cargo: str | None) -> dict:
    """{número: resposta} do caderno: o leitor de blocos (vários formatos de banca) e, se ele não decidir,
    o leitor antigo (bloco por cargo). Os dois recusam na dúvida (ErroGabarito)."""
    total = len(cad['questoes'])
    try:
        return blocos.escolher(blocos.ler_blocos(texto_g), texto_c, cargo or cad['cargo'], total, cad.get('marcas'))
    except gabarito.ErroGabarito as e:
        try:
            return parear.bloco_do_caderno(gab, cargo, cad['cargo'], total)['respostas']
        except gabarito.ErroGabarito:
            raise e from None


class Coleta:
    def __init__(self, raiz, slug: str, cliente: Cliente | None = None, cache=None, limite: int | None = None,
                 minutos: float | None = None, log=print):
        self.raiz = pathlib.Path(raiz)
        self.slug = slug
        self.banca = acervo.banca(self.raiz, slug)
        if self.banca is None:
            raise KeyError(f'A banca "{slug}" não está em bancas.json.')
        self.cliente = cliente or Cliente(log=log)
        self.cache = pathlib.Path(cache or os.environ.get('COLETOR_CACHE_DIR') or self.raiz / 'cache-pdfs')
        self.limite = limite
        self.prazo = time.monotonic() + (minutos or float(os.environ.get('COLETOR_MINUTOS', 45))) * 60
        self.log = log
        self.r = {'certames': 0, 'cadernos_novos': 0, 'baixados': 0, 'extraidos': 0, 'revisao': 0,
                  'sem_definitivo': 0, 'questoes_novas': 0, 'repetidas': 0, 'lotes': [], 'erros': []}
        self._pdfs: dict = {}
        self._zips: dict = {}

    # ------------------------------------------------------------------ utilidades

    def sem_tempo(self) -> bool:
        return time.monotonic() > self.prazo

    def nota(self, titulo: str, texto: str):
        acervo.anotar_para_o_dono(self.raiz, titulo, texto)
        if os.environ.get('GITHUB_ACTIONS'):
            # O workflow só faz commit de catalogo/, FILA.json, trabalho/, figuras/, CUSTO.md e bancas.json.
            p = self.raiz / 'catalogo' / '_para-o-dono.md'
            atual = p.read_text(encoding='utf-8') if p.exists() else '# Notas da coleta automática para o PARA-O-DONO.md\n'
            if f'— {titulo}\n' not in atual:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(atual.rstrip('\n') + f'\n\n## {acervo.hoje()} — {titulo}\n{texto}\n', encoding='utf-8')

    def marcar_bloqueio(self, e: ErroColeta):
        motivo = str(e)[:300]
        acervo.atualizar_banca(self.raiz, self.slug, bloqueada=True, motivo_bloqueio=motivo,
                               verificado=True, verificado_em=acervo.hoje(),
                               **({'robots_permite': False} if isinstance(e, ErroRobots) else {}),
                               **({'captcha_ou_login': True} if isinstance(e, ErroBloqueio) else {}))
        self.log(f'{self.slug}: BLOQUEADA ({motivo})')
        if isinstance(e, ErroBloqueio) and getattr(e, 'tipo', '') == 'login':
            self.nota(f'{self.slug}: site exige login', f'A banca {self.slug} pediu login em {e.url}. '
                      'O coletor não entra com senha; ela ficou marcada como bloqueada.')

    def pdf_local(self, url: str, sha: str | None = None) -> tuple[pathlib.Path, str]:
        """Caminho do PDF no cache (baixa se preciso) e o sha256."""
        if url in self._pdfs:
            return self._pdfs[url]
        if sha and (self.cache / f'{sha}.pdf').exists():
            self._pdfs[url] = (self.cache / f'{sha}.pdf', sha)
            return self._pdfs[url]
        url_zip, _, membro = url.partition('#')
        if membro and url_zip.lower().endswith('.zip'):  # caderno dentro de um zip (bancas/furb.py)
            if url_zip not in self._zips:
                self._zips = {url_zip: self.cliente.obter_binario(url_zip).conteudo}  # guarda só o último zip
            try:
                with zipfile.ZipFile(io.BytesIO(self._zips[url_zip])) as z:
                    dados = z.read(membro)
            except (zipfile.BadZipFile, KeyError) as e:
                raise pdf.ErroPdf(f'zip sem o arquivo {membro} ({e})')
            resp = None
        else:
            resp = self.cliente.obter_binario(url)
            dados = resp.conteudo
        if not dados.lstrip()[:5].startswith(b'%PDF'):
            raise pdf.ErroPdf(f'o link não devolveu um PDF ({(resp.tipo if resp else "") or "tipo desconhecido"})')
        novo = hashlib.sha256(dados).hexdigest()
        self.cache.mkdir(parents=True, exist_ok=True)
        destino = self.cache / f'{novo}.pdf'
        if not destino.exists():
            destino.write_bytes(dados)
        self._pdfs[url] = (destino, novo)
        return self._pdfs[url]

    # ------------------------------------------------------------------ etapas

    def catalogar(self):
        certames = adaptador(self.slug).catalogar(self.cliente, self.banca, log=self.log, raiz=self.raiz)
        todos = acervo.mesclar_catalogo(acervo.ler_catalogo(self.raiz, self.slug), certames)
        acervo.gravar_catalogo(self.raiz, self.slug, todos)
        quando = acervo.agora()
        fila, novos = acervo.mesclar_fila(acervo.ler_fila(self.raiz), acervo.itens_da_fila(self.slug, todos, quando), quando)
        acervo.gravar_fila(self.raiz, fila)
        docs = [d for c in todos for d in c['documentos']]
        tem_caderno = any(d['tipo'] == 'caderno' for d in docs)
        tem_def = any(d['tipo'] == 'gabarito_definitivo' for d in docs)
        campos = {'verificado': True, 'verificado_em': acervo.hoje(), 'robots_permite': True,
                  'publica_caderno': tem_caderno, 'publica_gabarito_definitivo': tem_def}
        if self.banca.get('bloqueada'):
            campos.update(bloqueada=False, motivo_bloqueio=None)
        acervo.atualizar_banca(self.raiz, self.slug, **campos)
        self.r['certames'] = len(certames)
        self.r['cadernos_novos'] = novos
        self.log(f'{self.slug}: {len(certames)} certames lidos, {novos} cadernos novos na fila')
        if certames and not tem_caderno:
            self.nota(f'{self.slug}: o site não publica cadernos',
                      f'A coleta de {acervo.hoje()} leu {len(certames)} certames de {self.slug} e nenhum tem caderno de '
                      'questões, só editais e gabaritos. Os cadernos precisam vir de outra fonte pública (site do órgão '
                      'ou diário oficial) para entrar na fila.')

    def _itens(self, estados):
        fila = acervo.ler_fila(self.raiz)
        return fila, [i for i in fila if i['banca'] == self.slug and i['estado'] in estados]

    def baixar(self):
        fila, itens = self._itens({'descoberto'})
        feitos = 0
        for item in itens:
            if self.limite is not None and feitos >= self.limite or self.sem_tempo():
                break
            if not item.get('urlGabarito'):
                self.r['sem_definitivo'] += 1
                continue
            try:
                _, sha_c = self.pdf_local(item['urlCaderno'], item.get('sha256Caderno'))
                cam_g, sha_g = self.pdf_local(item['urlGabarito'], item.get('sha256Gabarito'))
                gab = gabarito.parse_gabarito(pdf.texto(cam_g, layout=True)[0])
                # Prova com a resposta dentro (FURB, NC-UFPR): o "preliminar" das instruções não fala do gabarito.
                if gab['preliminar'] and not gab['definitivo'] and item['urlGabarito'] != item['urlCaderno']:
                    acervo.mudar_estado(item, 'descoberto', 'sem definitivo', urlGabarito='')
                    self.r['sem_definitivo'] += 1
                    continue
                acervo.mudar_estado(item, 'baixado', sha256Caderno=sha_c, sha256Gabarito=sha_g)
                self.r['baixados'] += 1
            except pdf.ErroPdf as e:
                acervo.mudar_estado(item, 'revisao', f'PDF: {e}')
                self.r['revisao'] += 1
                if 'senha' in str(e):
                    self.nota(f'{item["id"]}: PDF protegido', f'O PDF de {item["urlCaderno"]} ou do gabarito pede senha. '
                              'O coletor não quebra proteção; o item ficou em revisao.')
            except ErroRobots as e:
                acervo.mudar_estado(item, 'descartado', f'robots.txt não permite: {e.url}'[:300])
            except (ErroHttp, ErroRede) as e:
                if isinstance(e, ErroHttp) and e.bloqueante:
                    raise
                if isinstance(e, ErroRede) and e.ambiente:
                    raise
                acervo.mudar_estado(item, 'revisao', f'download: {e}'[:300])
                self.r['revisao'] += 1
            finally:
                feitos += 1
                acervo.gravar_fila(self.raiz, fila)

    def _preliminar(self, item) -> tuple:
        """Respostas do gabarito preliminar do mesmo certame/cargo, se publicado."""
        cert = next((c for c in acervo.ler_catalogo(self.raiz, self.slug) if c['id'] == item['certame']), None)
        if not cert:
            return None, cert
        prels = [d for d in cert['documentos'] if d['tipo'] == 'gabarito_preliminar']
        doc = acervo.escolher_documento_gabarito({'cargo': item.get('cargo')}, prels)
        if not doc:
            return None, cert
        try:
            cam, _ = self.pdf_local(doc['url'])
            return pdf.texto(cam, layout=True)[0], cert
        except (ErroColeta, pdf.ErroPdf):
            return None, cert

    def _outro_gabarito(self, item, texto_c, cad) -> dict | None:
        """Errata que só traz alguns cargos: procura o cargo nos outros gabaritos definitivos do certame."""
        cert = next((c for c in acervo.ler_catalogo(self.raiz, self.slug) if c['id'] == item['certame']), None)
        for d in (cert or {}).get('documentos', []):
            if d['tipo'] != 'gabarito_definitivo' or d.get('cargo') or d['url'] == item['urlGabarito']:
                continue
            try:
                cam, sha = self.pdf_local(d['url'])
                texto = pdf.texto(cam, layout=True)[0]
                gab = gabarito.parse_gabarito(texto)
                if gab['preliminar'] and not gab['definitivo']:
                    continue
                resp = respostas(texto, gab, texto_c, cad, item.get('cargo'))
            except (gabarito.ErroGabarito, pdf.ErroPdf, ErroColeta):
                continue
            item.update(urlGabarito=d['url'], sha256Gabarito=sha)
            return resp
        return None

    def _extrair_item(self, item) -> dict | None:
        cam_c, _ = self.pdf_local(item['urlCaderno'], item.get('sha256Caderno'))
        cam_g, _ = self.pdf_local(item['urlGabarito'], item.get('sha256Gabarito'))
        if pdf.sobreposto(cam_c):
            acervo.mudar_estado(item, 'revisao', 'PDF com o texto partido em pedaços sobrepostos (letras repetidas)')
            return None
        texto_c, ocr = pdf.texto(cam_c)
        # Modelo Cebraspe: o gabarito diz se é certo/errado ("Item") ou múltipla escolha ("Questão").
        resp, texto_g = None, pdf.texto(cam_g, layout=True)[0]
        try:
            lido = provas_cebraspe.gabarito(texto_g) if 'DEFINITIV' in chave(texto_g) else None
            if lido:
                cad = {'questoes': provas_cebraspe.caderno(cam_c, lido[0], lido[1]), 'cargo': None}
                resp = lido[1]
        except provas_cebraspe.ErroCebraspe as e:
            if extrair.formato_certo_errado(texto_c):
                acervo.mudar_estado(item, 'revisao', f'modelo Cebraspe: {e}'[:300])
                return None
        if resp is None:
            if extrair.formato_certo_errado(texto_c):
                acervo.mudar_estado(item, 'revisao', 'prova de certo/errado sem gabarito definitivo no modelo Cebraspe')
                return None
            cad = extrair.parse_caderno(texto_c)
        if resp is not None:
            pass
        elif item['urlGabarito'] == item['urlCaderno']:
            # A banca publica a prova definitiva com a correta marcada (NC-UFPR): as marcas são o gabarito.
            marcas = cad.get('marcas') or {}
            if len(marcas) < 0.9 * max(1, len(cad['questoes'])):
                acervo.mudar_estado(item, 'revisao', f'gabarito marcado na prova: só {len(marcas)} marcas em {len(cad["questoes"])} questões')
                return None
            resp = {n: {'letra': None if l == extrair.ANULADA else l, 'anulada': l == extrair.ANULADA, 'alterada': False, 'bruto': l}
                    for n, l in marcas.items()}
        else:
            gab = gabarito.parse_gabarito(texto_g)
            if gab['preliminar'] and not gab['definitivo']:
                acervo.mudar_estado(item, 'descoberto', 'sem definitivo', urlGabarito='')
                self.r['sem_definitivo'] += 1
                return None
            try:
                resp = respostas(texto_g, gab, texto_c, cad, item.get('cargo'))
            except gabarito.ErroGabarito as e:
                resp = self._outro_gabarito(item, texto_c, cad)
                if resp is None:
                    acervo.mudar_estado(item, 'revisao', f'pareamento: {e}'[:300])
                    return None
        boas, ruins, erro = extrair.aproveitar(cad['questoes'], resp)
        if erro:
            acervo.mudar_estado(item, 'revisao', f'extração: {erro}'[:300])
            return None
        cad['questoes'] = boas
        prel, cert = self._preliminar(item)
        if prel:
            try:
                difs = parear.divergencias_sem_marca(
                    resp, respostas(prel, gabarito.parse_gabarito(prel), texto_c, cad, item.get('cargo')))
            except gabarito.ErroGabarito:
                difs = []
            explicado = any(d['tipo'] == 'recursos' or 'RETIFIC' in chave(d['titulo'])
                            for d in (cert or {}).get('documentos', []))
            if difs and not explicado:
                lista = ', '.join(map(str, difs[:10]))
                acervo.mudar_estado(item, 'revisao', f'definitivo contradiz o preliminar sem retificação (questões {lista})')
                self.nota(f'{item["id"]}: definitivo contradiz o preliminar',
                          f'No caderno {item["urlCaderno"]}, o gabarito definitivo traz outra letra que o preliminar nas '
                          f'questões {lista}, sem marcar alteração e sem retificação publicada. O item ficou em revisao.')
                return None
        figs = figuras.recortar(cam_c, self.raiz, self.slug, item['id'], {q['numero'] for q in cad['questoes']})
        figuras.aplicar_avisos(cad['questoes'], figs)
        questoes = []
        for q in cad['questoes']:
            r = resp[q['numero']]
            avisos = list(q['avisos'])
            if r.get('alterada'):
                avisos.append('gabarito alterado após recurso')
            if ocr:
                avisos.append('texto lido por OCR: confira com o PDF')
            questoes.append({**q, 'gabarito': r.get('letra'), 'anulada': bool(r.get('anulada')), 'avisos': avisos})
        acervo.mudar_estado(item, 'extraido', **({'questoesFora': {str(n): d for n, d in ruins.items()}} if ruins else {}))
        return {'prova': {'url': item['urlCaderno'], 'cargo': item.get('cargo') or cad['cargo'] or '',
                          'ano': item.get('ano'), 'orgao': item.get('orgao') or '', 'certame': item['certame'],
                          'banca': item.get('bancaNome')},
                'questoes': questoes}

    def extrair(self):
        fila, itens = self._itens({'baixado'})
        cadernos, feitos = [], 0
        for item in itens:
            if self.limite is not None and feitos >= self.limite or self.sem_tempo():
                break
            feitos += 1
            try:
                c = self._extrair_item(item)
            except pdf.ErroPdf as e:
                acervo.mudar_estado(item, 'revisao', f'PDF: {e}')
                c = None
            except ErroRobots as e:
                acervo.mudar_estado(item, 'descartado', f'robots.txt não permite: {e.url}'[:300])
                c = None
            except (ErroHttp, ErroRede) as e:
                if (isinstance(e, ErroHttp) and e.bloqueante) or (isinstance(e, ErroRede) and e.ambiente):
                    raise
                acervo.mudar_estado(item, 'revisao', f'download: {e}'[:300])
                c = None
            if c:
                cadernos.append(c)
                self.r['extraidos'] += 1
            elif item['estado'] == 'revisao':
                self.r['revisao'] += 1
            acervo.gravar_fila(self.raiz, fila)
        if cadernos:
            res = lotes.gravar(self.raiz, self.slug, cadernos)
            self.r['questoes_novas'] += res['novas']
            self.r['repetidas'] += res['repetidas']
            self.r['lotes'] += res['lotes']

    def resumo(self) -> str:
        r = self.r
        return (f'Resumo {self.slug}: {r["certames"]} certames lidos, {r["cadernos_novos"]} cadernos novos na fila, '
                f'{r["baixados"]} baixados, {r["extraidos"]} extraídos, {r["revisao"]} em revisão, '
                f'{r["sem_definitivo"]} sem gabarito definitivo, {r["questoes_novas"]} questões novas '
                f'({r["repetidas"]} repetidas viraram ocorrência), lotes: {", ".join(r["lotes"]) or "nenhum"}.')


def main(argv=None, raiz=None, cliente=None, log=print) -> int:
    ap = argparse.ArgumentParser(prog='coletor.py', description='Coletor de provas do Fuse Aprova')
    ap.add_argument('comando', choices=['catalogar', 'baixar', 'extrair', 'tudo', 'pci'])
    ap.add_argument('--banca', required=True, help='slug da banca em bancas.json')
    ap.add_argument('--limite', type=int, default=None, help='máximo de cadernos baixados/extraídos nesta execução')
    ap.add_argument('--paginas', type=int, default=30, help='pci: máximo de páginas de lista')
    ap.add_argument('--minutos', type=float, default=None, help='tempo máximo (padrão: COLETOR_MINUTOS ou 45)')
    ap.add_argument('--raiz', default=None, help='raiz do acervo (padrão: a pasta acima de coletor/)')
    try:
        args = ap.parse_args(argv)
    except SystemExit as e:
        return SAIDA_USO if e.code else SAIDA_OK
    raiz = pathlib.Path(raiz or args.raiz or acervo.raiz_padrao())
    try:
        c = Coleta(raiz, args.banca, cliente=cliente, limite=args.limite, minutos=args.minutos, log=log)
    except KeyError as e:
        log(str(e).strip('"\''))
        return SAIDA_USO
    if c.banca.get('bloqueada') and args.comando != 'catalogar':
        log(f'{args.banca} está marcada como bloqueada ({c.banca.get("motivo_bloqueio") or "sem motivo"}). '
            'Rode "catalogar" para testar de novo.')
        return SAIDA_BLOQUEIO
    codigo = SAIDA_OK
    try:
        if args.comando == 'pci':
            pci.catalogar(c.cliente, raiz, c.banca, max_paginas=args.paginas, log=log)
            return SAIDA_OK
        if args.comando in ('catalogar', 'tudo'):
            c.catalogar()
        if args.comando in ('baixar', 'tudo'):
            c.baixar()
        if args.comando in ('extrair', 'tudo'):
            c.extrair()
        if args.comando == 'tudo' and (c.r['extraidos'] or c.r['cadernos_novos']):
            acervo.anotar_custo_coleta(raiz, args.banca, c.r['extraidos'], c.r['questoes_novas'],
                                       f'{c.r["revisao"]} em revisão' if c.r['revisao'] else '')
    except (ErroBloqueio, ErroRobots) as e:
        c.marcar_bloqueio(e)
        codigo = SAIDA_BLOQUEIO
    except ErroHttp as e:
        if e.bloqueante:
            c.marcar_bloqueio(e)
            codigo = SAIDA_BLOQUEIO
        else:
            log(f'{args.banca}: erro HTTP {e}')
            codigo = SAIDA_ERRO
    except ErroRede as e:
        log(f'{args.banca}: erro de rede{" do ambiente (não marca a banca)" if e.ambiente else ""}: {e}')
        codigo = SAIDA_ERRO
    except LookupError as e:
        log(f'{args.banca}: {e}')
        codigo = SAIDA_ERRO
    except Exception:  # noqa: BLE001 - o resumo sai mesmo assim
        log(traceback.format_exc())
        codigo = SAIDA_ERRO
    if c.sem_tempo():
        log('Tempo esgotado: o resto fica para a próxima execução.')
    log(c.resumo())
    return codigo


if __name__ == '__main__':
    sys.exit(main())
