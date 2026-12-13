"""Adaptador do JC Concursos e a banca que vai até o pacote (segurança de Palmital)."""
import json, pathlib, subprocess, sys

import acervo
from bancas import jcconcursos

LISTA = '''<a href="/provas/por-organizadora/vunesp">Vunesp</a>
<a href="/provas/prova-concurso-pm-sp-soldado-2019-55668">PM SP</a>
<a href="/provas/prova-concurso-pm-sp-soldado-2019-55668">repetido</a>
<a href="/provas/prova-camara-superior-2016-47776">Câmara</a>'''

PROVA = '''<html><h1>Prefeitura de Exemplo/SP - Agente Administrativo - 2019</h1>
<a href="/media/uploads/provas/provas/2019/55668.pdf">Prova</a>
<a href="/media/uploads/provas/gabaritos/2019/55668.pdf">Gabarito</a>
<a href="/media/outros/edital.pdf">Edital</a></html>'''


def test_links_de_provas_sem_repetir():
    ids = [i for i, _ in jcconcursos.links_de_provas(LISTA)]
    assert ids == ['55668', '47776']


def test_gabarito_do_jc_e_preliminar_por_padrao():
    c = jcconcursos.certame_da_prova(PROVA, 'https://jcconcursos.com.br/provas/x-55668', '55668', 'vunesp', False, 'Vunesp')
    tipos = sorted(d['tipo'] for d in c['documentos'])
    assert tipos == ['caderno', 'gabarito_preliminar']
    assert c['bancaNome'] == 'Vunesp'


def test_gabarito_oficial_aceito_quando_o_dono_liga():
    c = jcconcursos.certame_da_prova(PROVA, 'https://jcconcursos.com.br/provas/x-55668', '55668', 'vunesp', True, 'Vunesp')
    assert sorted(d['tipo'] for d in c['documentos']) == ['caderno', 'gabarito_definitivo']


def test_cargo_e_o_titulo_e_nao_o_texto_do_link():
    html = PROVA.replace('>Prova<', '>Download<').replace('>Gabarito<', '>Download<')
    c = jcconcursos.certame_da_prova(html, 'https://jcconcursos.com.br/provas/x-55668', '55668', 'vunesp', False, 'Vunesp')
    assert {d['cargo'] for d in c['documentos']} == {c['nome']}
    texto = html.replace('<html>', '<html><p>Confira a prova anterior do Concurso Prefeitura para o cargo '
                                   'Agente Administrativo com o gabarito, organizada pela Vunesp</p>')
    c = jcconcursos.certame_da_prova(texto, 'https://jcconcursos.com.br/provas/x-55668', '55668', 'vunesp', False, 'Vunesp')
    assert {d['cargo'] for d in c['documentos']} == {'Agente Administrativo'} and c['orgao'] == 'Prefeitura'


class _Cliente:
    """Duas organizadoras com 3 provas cada, numa página só."""
    def obter_texto(self, url):
        class R: pass
        r = R(); r.url = url; r.texto = PROVA
        if 'por-organizadora' in url:
            base = 100 if '/aaa' in url else 200
            r.texto = '' if 'page=' in url else ''.join(f'<a href="/provas/prova-{base + n}">p</a>' for n in range(3))
        return r


def test_cada_coleta_avanca_e_rele_quando_o_gabarito_passa_a_valer(tmp_path):
    banca = {'slug': 'jcconcursos', 'coleta': {'organizadoras': {'aaa': 'A', 'bbb': 'B'}, 'max_certames': 4}}

    def rodar():
        novos = jcconcursos.catalogar(_Cliente(), banca, log=lambda *_: None, raiz=tmp_path)
        acervo.gravar_catalogo(tmp_path, 'jcconcursos',
                               acervo.mesclar_catalogo(acervo.ler_catalogo(tmp_path, 'jcconcursos'), novos))
        return [c['id'] for c in novos]

    assert rodar() == ['aaa-100', 'aaa-101', 'aaa-102', 'bbb-200']
    assert rodar() == ['bbb-201', 'bbb-202']
    assert rodar() == []
    banca['coleta']['aceitar_gabarito_oficial'] = True
    assert len(rodar()) == 4 and len(rodar()) == 2 and rodar() == []


def _pacote(tmp_path, slug, nome_bancas, banca_prova=None):
    raiz = tmp_path
    (raiz / 'bancas.json').write_text(json.dumps({'bancas': [{'slug': slug, 'nome': nome_bancas}]}), encoding='utf-8')
    (raiz / 'assuntos-prod.tsv').write_text('portugues|crase|Crase\n', encoding='utf-8')
    prova = {'cargo': 'Agente', 'ano': 2019, 'orgao': 'Pref. X', **({'banca': banca_prova} if banca_prova else {})}
    t = {'lote': 'lote-001', 'provas': {'u1': prova}, 'questoes': [{
        'numero': 1, 'textoApoio': None, 'enunciado': 'Qual?', 'alternativas': [{'letra': l, 'texto': l} for l in 'ABCD'],
        'gabaritoOficial': 'A', 'anulada': False, 'conflito': False, 'avisos': [],
        'ocorrencias': [{'url': 'u1', 'numero': 1, 'gabarito': 'A', 'anulada': False, 'cargo': 'Agente', 'certame': 'c1'}]}]}
    e = {'questoes': [{'n': 1, 'r': 'A', 'd': 'portugues', 'a': 'crase', 'f': 2, 'di': 'd', 'ex': 'e', 'db': 'b'}]}
    for pasta_, dado in (('trabalho', t), ('enriquecido', e)):
        (raiz / pasta_ / slug).mkdir(parents=True)
        (raiz / pasta_ / slug / 'lote-001.json').write_text(json.dumps(dado), encoding='utf-8')
    saida = raiz / 'lotes' / slug / 'p.json'
    script = pathlib.Path(__file__).resolve().parents[2] / 'ferramentas' / 'pacote.py'
    r = subprocess.run([sys.executable, '-I', '-X', 'utf8', str(script), str(raiz), slug, str(saida), '1', '1'],
                       capture_output=True, text=True)
    return r, saida


def test_pacote_sempre_diz_a_banca(tmp_path):
    r, saida = _pacote(tmp_path, 'jcconcursos', 'JC Concursos', banca_prova='Vunesp')
    assert r.returncode == 0, r.stderr
    assert [p['banca'] for p in json.loads(saida.read_text(encoding='utf-8'))['provas']] == ['Vunesp']


def test_pacote_usa_o_nome_de_bancas_json(tmp_path):
    r, saida = _pacote(tmp_path, 'quadrix', 'Quadrix')
    assert r.returncode == 0, r.stderr
    assert json.loads(saida.read_text(encoding='utf-8'))['provas'][0]['banca'] == 'Quadrix'


def test_pacote_recusa_outra_banca_com_nome_fau(tmp_path):
    r, _ = _pacote(tmp_path, 'jcconcursos', 'JC Concursos', banca_prova='FAU-Unicentro')
    assert r.returncode != 0 and 'Palmital' in (r.stdout + r.stderr)
