import pytest

from conftest import TransporteFalso, fixture
from rede import (Cliente, ErroBloqueio, ErroHttp, ErroRede, ErroRobots, Limitador, crawl_delay,
                  detectar_bloqueio_html, parse_robots, robots_permite, situacao_pela_resposta)

UA = 'FuseAprovaColetor/1.0'


def cliente(rotas, relogio, **kw):
    t = TransporteFalso(rotas)
    return Cliente(transporte=t, relogio=relogio, dormir=relogio.dormir, **kw), t


def test_robots_do_pci_proibe_pdf_e_libera_listas():
    g = parse_robots(fixture('pci_robots.txt'))
    assert robots_permite(g, UA, 'https://www.pciconcursos.com.br/provas/fundatec')
    assert not robots_permite(g, UA, 'https://www.pciconcursos.com.br/provas/x/prova.pdf')
    assert not robots_permite(g, UA, 'https://www.pciconcursos.com.br/acesso/login')
    assert robots_permite(g, UA, 'https://www.pciconcursos.com.br/robots.txt')


def test_robots_grupo_proprio_regra_mais_longa_e_crawl_delay():
    g = parse_robots('User-agent: *\nDisallow: /\n\nUser-agent: FuseAprovaColetor\nDisallow: /a\nAllow: /a/b$\nCrawl-delay: 5\n')
    assert robots_permite(g, UA, 'https://x.br/qualquer')
    assert not robots_permite(g, UA, 'https://x.br/a/c')
    assert robots_permite(g, UA, 'https://x.br/a/b')
    assert not robots_permite(g, UA, 'https://x.br/a/b/c')
    assert crawl_delay(g, UA) == 5
    assert not robots_permite(g, 'OutroRobo/1.0', 'https://x.br/qualquer')


def test_situacao_pela_resposta():
    assert situacao_pela_resposta(404, '').tipo == 'liberado'
    assert situacao_pela_resposta(503, '').tipo == 'bloqueado'
    assert situacao_pela_resposta(200, 'User-agent: *\nDisallow:\n').tipo == 'regras'


def test_limitador_espera_dois_segundos_por_host(relogio):
    lim = Limitador(2.0, relogio, relogio.dormir)
    lim.aguardar('a.br')
    lim.aguardar('b.br')
    lim.aguardar('a.br')
    assert relogio.dormidas == [2.0]


def test_cliente_respeita_robots_e_limite(relogio):
    c, t = cliente({
        'https://x.br/robots.txt': (200, 'User-agent: *\nDisallow: /privado\n', {'content-type': 'text/plain'}),
        'https://x.br/a': (200, '<html>ok</html>'),
        'https://x.br/b': (200, '<html>ok b</html>'),
    }, relogio)
    assert c.obter_texto('https://x.br/a').texto == '<html>ok</html>'
    c.obter_texto('https://x.br/b')
    with pytest.raises(ErroRobots):
        c.obter_texto('https://x.br/privado/1')
    assert [u for u, _ in t.chamadas].count('https://x.br/robots.txt') == 1
    assert all(cab['User-Agent'].startswith('FuseAprovaColetor/1.0') for _, cab in t.chamadas)
    assert relogio.dormidas == [2.0, 2.0]  # robots -> a -> b, sempre 2 s no mesmo host


def test_robots_bloqueia_redirecionamento(relogio):
    c, _ = cliente({
        'https://x.br/robots.txt': (200, 'User-agent: *\nDisallow: /secreto\n'),
        'https://x.br/ir': (302, '', {'Location': '/secreto/arquivo'}),
    }, relogio)
    with pytest.raises(ErroRobots):
        c.obter_texto('https://x.br/ir')


def test_captcha_login_e_desafio_viram_bloqueio(relogio):
    c, _ = cliente({
        'https://x.br/robots.txt': (404, ''),
        'https://x.br/captcha': (200, fixture('pci_prova_captcha.html')),
        'https://x.br/login': (200, '<form><input type="password" name="s"></form>'),
        'https://x.br/vazio': (202, ''),
        'https://x.br/cf': (403, '<title>Just a moment...</title>', {'cf-mitigated': 'challenge'}),
        'https://x.br/ir': (302, '', {'Location': '/conta/login'}),
        'https://x.br/conta/login': (200, 'x'),
    }, relogio)
    for url, tipo in (('captcha', 'captcha'), ('login', 'login'), ('vazio', 'desafio'), ('cf', 'desafio'), ('ir', 'login')):
        with pytest.raises(ErroBloqueio) as e:
            c.obter_texto(f'https://x.br/{url}')
        assert e.value.tipo == tipo and e.value.bloqueante
    r = c.obter_texto('https://x.br/captcha', permitir_bloqueio=True)
    assert detectar_bloqueio_html(r.texto)[0] == 'captcha'


def test_403_do_site_e_bloqueante_e_proxy_nao(relogio):
    def proxy():
        raise ErroRede('https://y.br/robots.txt', 'CONNECT 403', ambiente=True)
    c, _ = cliente({'https://x.br/robots.txt': (404, ''), 'https://x.br/p': (403, 'proibido'),
                    'https://y.br/robots.txt': proxy}, relogio)
    with pytest.raises(ErroHttp) as e:
        c.obter_texto('https://x.br/p')
    assert e.value.bloqueante
    with pytest.raises(ErroRede) as e2:
        c.obter_texto('https://y.br/p')
    assert e2.value.ambiente and not e2.value.bloqueante


def test_retry_com_espera_em_erro_temporario(relogio):
    respostas = iter([(503, ''), (503, '', {'Retry-After': '30'}), (200, '<html>ok</html>')])
    c, _ = cliente({'https://x.br/robots.txt': (404, ''), 'https://x.br/a': lambda: next(respostas)}, relogio)
    assert c.obter_texto('https://x.br/a').status == 200
    assert 5.0 in relogio.dormidas and 30.0 in relogio.dormidas


def test_retry_desiste_e_robots_inacessivel_bloqueia(relogio):
    c, _ = cliente({'https://x.br/robots.txt': (500, '')}, relogio, tentativas=2)
    with pytest.raises(ErroRobots):
        c.obter_texto('https://x.br/a')


def test_binario_recusa_html_de_captcha(relogio):
    c, _ = cliente({'https://x.br/robots.txt': (404, ''),
                    'https://x.br/a.pdf': (200, fixture('pci_prova_captcha.html'), {'content-type': 'text/html'}),
                    'https://x.br/b.pdf': (200, b'%PDF-1.4 ...', {'content-type': 'application/pdf'})}, relogio)
    with pytest.raises(ErroBloqueio):
        c.obter_binario('https://x.br/a.pdf')
    assert c.obter_binario('https://x.br/b.pdf').conteudo.startswith(b'%PDF')


def test_user_agent_obrigatorio():
    with pytest.raises(ValueError):
        Cliente(user_agent='  ')
