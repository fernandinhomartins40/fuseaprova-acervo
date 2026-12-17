# Como resolver (passo a passo do Resolvedor)

Vale para qualquer banca. `RAIZ` = a raiz deste repositório; `B` = o slug da banca (de `bancas.json`).
Python sempre com `-I -X utf8`. Regras do plano: gabarito **definitivo** apenas; enunciado, alternativas e
gabarito **nunca** mudam; só questões novas entram; nada de PDF no repositório.

## Layout
| Pasta | Conteúdo | Quem grava |
|---|---|---|
| `trabalho/B/lote-NNN.json` | até 40 questões **com** gabarito: `provas{url:{cargo,ano,orgao}}` e `questoes[]` (`numero, textoApoio, enunciado, alternativas[{letra,texto}], gabaritoOficial, anulada, conflito, avisos, ocorrencias[{url,numero,gabarito,anulada}]`) | coletor Python (`coletor/coletor.py tudo`, ver `coletor/LEIA-ME.md`) |
| `cego/B/lote-NNN.json` | o mesmo, sem gabarito | `ferramentas/cegar.py` |
| `enriquecido/B/lote-NNN.json` | a resolução | você |
| `lotes/B/lote-NNN.json` | pacote `fuse-aprova/conteudo@1`, o que o `conteudo:aplicar` lê | `ferramentas/pacote.py` |
| `assuntos-prod.tsv` | `disciplina\|slug\|nome` dos assuntos que a produção já usa | exportado da produção (ver `PARA-O-DONO.md`) |

## Passo a passo
1. Em `FILA.json`, pegue até 5 itens `extraido` da banca (o primeiro da lista). Se a semana já passou do teto no `CUSTO.md`, pare.
2. Gere o lote cego (se ainda não existe): `python -I -X utf8 ferramentas/cegar.py RAIZ B lote-NNN`.
3. **Resolva às cegas:** `python -I -X utf8 ferramentas/mostrar.py RAIZ B lote-NNN`. Não abra `trabalho/` antes de terminar.
   Linha `FIGURA:` é o recorte em PNG da imagem da questão (em `figuras/B/`): abra e confira se está completo.
   Sem recorte legível e a questão depende da imagem: `img:true`.
4. Escreva `enriquecido/B/lote-NNN.json`: `{"assuntosNovos":[{disciplina,slug,nome}], "questoes":[...]}`, uma entrada por questão, com:
   `n` posição, `r` resposta própria, `d` disciplina, `a` assunto (slug existente), `ar` áreas (só em `especificos`),
   `f` dificuldade 1 a 3, `di` dica, `ex` explicação, `db` dica de bolso, e quando couber `img` (depende de imagem),
   `des` (lei mudou), `rev` (mandar para revisão), `obs`, `seg` (letra da segunda leitura), `fx`, `corta`.
   Exemplo completo: `ferramentas/fau-2026/exemplo-lote-enriquecido.json`.
5. Confira: `python -I -X utf8 ferramentas/conferir.py RAIZ B lote-NNN`. Corrija os ERRO (sai com código 1). Para cada DIVERGE,
   releia a questão: se o gabarito definitivo está certo, anote a letra em `seg`; se parece errado, ponha `rev:true` e `obs`.
   Nunca "ajuste" a resposta para bater.
6. Monte o pacote: `python -I -X utf8 ferramentas/pacote.py RAIZ B lotes/B/lote-NNN.json NNN NNN`.
   Regras: `publicada` só se `r` (ou `seg`) bate com o definitivo, sem imagem/lei mudada; senão `revisao`; anulada pela banca: `anulada`;
   mesma questão em outro cargo: `rascunho`. Questão de lei que mudou (licitações, reforma tributária) → `des:true`.
7. Atualize o item da `FILA.json` para `conferido` (ou `revisao`/`descartado` com o motivo) e some o lote em `CUSTO.md`.
8. Commit no acervo (`feat(acervo): lote NNN da banca B`) e push. **Quem publica é o workflow `acervo-aplicar.yml`**, com backup e `--simular`. Você nunca aplica em produção.

## Provas antigas (D76: valem desde 2010)
- **Ortografia:** prova anterior a 2016 pode cobrar a regra antiga (trema, acento de "idéia" e "vôo", hífen antigo). Se a resposta depende da regra antiga, `des:true` e `obs`.
- **Lei que mudou:** confira se a lei cobrada ainda vale como a prova diz (licitações 8.666 → 14.133, reforma trabalhista, CPC de 2015, LGPD, Novo Ensino Médio, reforma tributária). Mudou: `des:true` e `obs`.
- **Atualidades:** "atual" é o ano da prova; questão que só faz sentido naquela época: `des:true`.

## Formatos de questão
- **5 ou 4 alternativas:** responda com a letra, só entre as que existem na questão.
- **Certo/errado (Cebraspe):** a questão vem com duas alternativas, A) Certo e B) Errado. O enunciado é o comando
  ("julgue os itens a seguir") seguido da afirmação. Julgue a afirmação: `r` é `A` se estiver certa e `B` se estiver errada.
  Na explicação, diga por que a afirmação está certa ou errada, sem citar "letra A" ou "letra B".
  Um detalhe errado torna a afirmação inteira errada.

## Em caso de dúvida
Gabarito suspeito, banca duvidosa ou questão sem como resolver: `rev:true` + `obs`, e anote em `PARA-O-DONO.md` se for decisão de dono.
