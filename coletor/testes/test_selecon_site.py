"""Selecon pelo site institucional."""
from bancas import selecon_site

PAGINA = '''<html><title>002/2022/GMMA - INSTITUTO SELECON</title><body><div class="jet-accordion">
<div class="jet-accordion__item"><div class="jet-toggle__control">Editais</div><div class="jet-toggle__content"><div class="jet-toggle__content-inner">
<a href="https://selecon.org.br/wp-content/uploads/2022/08/EDITAL.pdf">Edital</a></div></div></div>
<div class="jet-accordion__item"><div class="jet-toggle__control">Provas e Gabaritos</div><div class="jet-toggle__content"><div class="jet-toggle__content-inner">
<p><strong>24/08/2022 – Clique nos links abaixo e acesse o Gabarito Oficial</strong></p>
<a href="https://selecon.org.br/wp-content/uploads/2022/08/GABARITO-OFICIAL-PROVA-A-Guarda.pdf">Guarda Municipal – Prova A</a>
<a href="https://selecon.org.br/wp-content/uploads/2022/08/GAB-PREL-NIVEL-SUPERIOR-ENGENHEIRO-FIM.pdf">Engenheiro</a>
<p><strong>10/08/2022 – Clique nos links abaixo e acesse o Gabarito Preliminar</strong></p>
<a href="https://selecon.org.br/wp-content/uploads/2022/08/GAB-PREL-PROVA-A-Guarda.pdf">Guarda Municipal – Prova A</a>
<p><strong>08/08/2022 – Clique nos links abaixo e acesse as Provas</strong></p>
<a href="https://selecon.org.br/pdfs/GMMA/PROVA-A-Guarda.pdf">Guarda Municipal – Prova A</a>
<a href="https://selecon.org.br/pdfs/GMMA/RESULTADO_PRELIMINAR.pdf">Resultado</a></div></div></div>
<div class="jet-accordion__item"><div class="jet-toggle__control">Prova Prática</div><div class="jet-toggle__content"><div class="jet-toggle__content-inner">
<a href="https://selecon.org.br/wp-content/uploads/2022/08/PRATICA.pdf">Prova prática</a></div></div></div>
</div></body></html>'''


def test_caderno_e_gabarito_oficial_do_mesmo_cargo():
    c = selecon_site.certame(PAGINA, 'https://selecon.org.br/concursos/002-2022-gmma/')
    assert (c['id'], c['ano'], c['nome']) == ('selecon-site-002-2022-gmma', 2022, '002/2022/GMMA')
    assert [(d['tipo'], d['url'].rsplit('/', 1)[1]) for d in c['documentos']] == [
        ('gabarito_definitivo', 'GABARITO-OFICIAL-PROVA-A-Guarda.pdf'), ('caderno', 'PROVA-A-Guarda.pdf')]
    assert c['documentos'][0]['cargo'] == c['documentos'][1]['cargo'] == 'Guarda Municipal – Prova A'


def test_sitemap_so_concursos():
    xml = '<loc>https://selecon.org.br/concursos/a/</loc><loc>https://selecon.org.br/noticia/b/</loc>'
    assert selecon_site.paginas(xml) == ['https://selecon.org.br/concursos/a/']
