# Importação das provas FAU 2026 (a partir de 22/11/2026)

217 cadernos de 12 certames com gabarito DEFINITIVO da FAU. Nova Prata (Prefeitura e Câmara) e a
Residência 2027 ficam para quando sair o definitivo.

## Passos
Rodar de `C:/FuseDev/fuseaprova` (Python com `-I -X utf8`). `D` = `importacao/dados`.

1. `scripts/parear.py` lê a capa de cada caderno e acha o bloco no gabarito definitivo → `D/mapa.json`.
   Borrazópolis, Assistente de Secretaria Escolar, usa a retificação de 07/07/2026.
2. `scripts/preparar.py` tira o que já está no banco (Ariranha, menos 2 cargos), põe o Fono de
   Rio Azul (PCI) e a chave da prova no pacote → `D/mapa2.json`.
3. `scripts/extrair2026.tmp.ts` (copiar para `packages/crawler/src`, rodar e apagar) usa o importador
   do repositório → `D/extraido/`.
4. `scripts/consolidar.py D .` junta as repetidas entre cargos, tira as que já existem no banco
   (`D/prod-questoes.jsonl`) e monta `trabalho/` (com gabarito) e `cego/` (sem gabarito):
   4.940 questões únicas em 124 lotes.
5. Para cada lote: `scripts/mostrar.py . lote-NNN` (cego), resolver e escrever
   `enriquecido/lote-NNN.json`; depois `scripts/conferir.py D . lote-NNN` compara com o gabarito.
6. `scripts/pacote.py D . <saida> <ini> <fim> [--com-ja-no-banco]` monta o pacote
   `fuse-aprova/conteudo@1`, que é aplicado com `conteudo:aplicar` dentro do container da API.

## Campos de `enriquecido/lote-NNN.json`
`n` posição no lote, `r` resposta própria (resolvida sem ver o gabarito), `d` disciplina, `a` assunto,
`ar` áreas, `f` dificuldade (1 a 3), `di` dica, `ex` explicação, `db` dica de bolso,
`img` depende de imagem, `des` lei mudou, `rev` mandar para revisão, `obs` observação,
`seg` letra da segunda leitura (quando divergiu e a releitura confirmou o gabarito oficial).

## Regras
- Publicada só quando a resposta própria bate com o gabarito definitivo (ou a segunda leitura
  confirma), com material completo, sem depender de imagem e sem lei desatualizada; senão, revisão.
- Enunciado, alternativas e gabarito nunca mudam. Limpezas automáticas do `pacote.py`: o título
  "CONHECIMENTOS BÁSICOS DE INFORMÁTICA" grudado na alternativa E (CIS, 2 questões) e a "FOLHA
  RASCUNHO DA PROVA DISSERTATIVA" grudada na alternativa E (Borrazópolis, 11 questões). O campo `fx`
  só corrige negrito (`*`) que o extrator pôs errado: o texto sem `*` tem de ficar idêntico.
- Questão com alternativa vazia (alternativas só em imagem) fica fora do pacote: o `pacote.py` a pula
  e lista no fim, porque o validador do `conteudo:aplicar` recusa alternativa sem texto.
- A mesma questão em outros cargos e as que já existiam no banco entram como `rascunho`, só para
  guardar a prova de origem.
- O pacote leva todos os assuntos com o nome da produção (senão uma seção nova sai como "Seção").

## Aplicado em produção
- Lote 1 (22/11, 20h09): 40 publicadas, 59 rascunhos, 2 anuladas; seção nova "Eletricidade
  básica" no Administrativo. Backup antes: `C:/Users/fusea/Backups/fuseaprova/2026-11-22/antes_import_fau2026_lote001_200835.dump`.
- Lotes 2 a 10 (22/11, 20h40): 343 publicadas, 8 em revisão, 9 anuladas, 306 rascunhos; seções novas
  "Improbidade administrativa", "Prevenção e combate a incêndio" e "Orçamento público". Backup antes:
  `antes_import_fau2026_lotes002-010_203307.dump`. Produção: 10.970 publicadas.
- Lotes 11 a 25 (22/11, 22h42): 579 publicadas, 12 em revisão, 13 anuladas, 431 rascunhos; seções
  novas "Atendimento ao público" (Educação), "Fonoaudiologia: voz", "Fonoaudiologia: motricidade
  orofacial e deglutição", "Fonoaudiologia: linguagem e fala", "Fonoaudiologia: audiologia" (Saúde
  superior) e "Primeiros socorros" (Serviços gerais). Backup antes:
  `antes_import_fau2026_lotes011-025_224026.dump`. Produção: 11.549 publicadas.
- Lotes 26 a 33 (22/11, 23h10): 306 publicadas, 10 em revisão, 14 anuladas, 595 rascunhos; nenhuma
  seção nova. Backup antes: `antes_import_fau2026_lotes026-033_230928.dump`. Produção: 11.855 publicadas.
- Lotes 34 a 40 (23/11, 12h14): 266 publicadas, 6 em revisão, 18 anuladas, 110 rascunhos; seções novas
  "Análises clínicas" (Saúde nível médio), "Doenças crônicas não transmissíveis", "Segurança do
  paciente" e "Promoção da saúde" (Saúde superior). Backup antes:
  `2026-11-23/antes_import_fau2026_lotes034-040_121316.dump`. Produção: 12.121 publicadas.
- Lotes 41 a 50 (23/11, 12h34): 378 publicadas, 16 em revisão, 4 anuladas, 45 rascunhos; seção nova
  "Atendimento ao público" (Saúde superior). Ficaram fora do pacote 046 #10 e 047 #40 (alternativas só
  em imagem, que o validador recusa). Backup antes:
  `2026-11-23/antes_import_fau2026_lotes041-050_123235.dump`. Produção: 12.499 publicadas.
- Lotes 51 a 60 (23/11, 12h57): 383 publicadas, 8 em revisão, 8 anuladas, 524 rascunhos; seções novas
  "Segurança do paciente" (Saúde nível médio), "Ética no serviço público" (Social e jurídico) e
  "Concordância nominal" (Língua Portuguesa). Ficou fora do pacote 052 #10 (luvas só em imagem).
  Backup antes: `2026-11-23/antes_import_fau2026_lotes051-060_125633.dump`. Produção: 12.882 publicadas.
- Lotes 61 a 70 (23/11, 20h24): 390 publicadas, 9 em revisão, 1 anulada; seções novas "Estruturas e
  fundações" (Administrativo), "Atenção Básica (PNAB)" (Educação) e "Alimentação e nutrição" (Serviços
  gerais). Cortes de texto grudado: 065 #36 E e 066 #1 E (caso clínico das questões seguintes).
  Backup antes: `2026-11-23/antes_import_fau2026_lotes061-070_202311.dump`. Produção: 13.272 publicadas.
- Lotes 71 a 80 (23/11, 20h37): 391 publicadas, 8 em revisão, 1 anulada; assuntos novos "Língua
  espanhola" e "Língua inglesa"; seções novas "Língua espanhola", "Língua inglesa" (Educação),
  "Fundamentos da educação" e "Didática e avaliação" (Social e jurídico). Backup antes:
  `2026-11-23/antes_import_fau2026_lotes071-080_203614.dump`. Produção: 13.663 publicadas.
- Lotes 81 a 90 (23/11, 20h53): 386 publicadas, 7 em revisão, 7 anuladas; assuntos novos "Defesa
  civil" e "Saneamento básico"; seções novas "Geografia do Brasil" (Gerais), "Zootecnia e produção
  animal" (Administrativo), "Limpeza e conservação", "Defesa civil" e "Meio ambiente" (Operacional),
  "Saneamento básico" (Saúde médio) e "Legislação profissional da odontologia" (Saúde superior).
  Backup antes: `2026-11-23/antes_import_fau2026_lotes081-090_205204.dump`. Produção: 14.049 publicadas.

## Questões mandadas para revisão (rev/img), por lote
Ficam no painel com a observação (`obs`); o dono decide. 003 #16 (tabela), 004 #1, 006 #13 e #37,
008 #38, 009 #2 e #22, 010 #32, 012 #30 (gabarito parece errado: crase), 013 #16 (gabarito parece
errado: Lei de Ohm), 013 #28 (símbolo), 013 #30, 014 #2, 015 #25, 016 #8 e #15, 020 #7, 022 #24,
022 #34 (imagem do dente), 025 #34, 027 #11 e #39, 029 #34 (símbolo), 030 #1 (símbolo), 032 #23 e #38,
033 #16 (gabarito parece errado: Harvey), 033 #18 (fórmulas), 033 #19 e 033 #26 (hachuras), 036 #10
(imagem da chave), 036 #18 (imagem), 036 #20 (bico injetor não é só do diesel), 037 #3 (imagem), 038 #3
(quem determina o acolhimento) e 040 #19 (gráfico de DDA), 041 #26, 041 #35 e #36 (gabarito parece
errado: áreas), 042 #7 (enunciado trocado), 043 #26 (teste de compressão), 045 #4 (jabuti), 046 #1 (prefeito
de Marmeleiro) e #16 (registro do escolar), 046 #8 e 048 #1, #8, #13 e #17 (imagens), 047 #35 (gabarito
parece errado: art. 166 do CTB), 048 #5 (traço 1:5) e 050 #39 (NOB-SUAS), 054 #33 (Lei Orgânica de Paula Freitas:
competências; enunciado com "CORRETAMENTE"), 055 #24 (apoio de outra questão grudado: "Seu Agenor"),
057 #22, #23, #28, #29 e #34 (figuras: NBR 9050, terreno, esquadrias, hachuras) e 060 #8 (nenhuma
alternativa certa: sem a VPD de juros o resultado fica maior, não menor), 064 #21 (Código de Obras: vagas), 064 #25,
#26, #27 e #29 (imagens: hachuras, satélite, terreno), 066 #4 e #5 (o caso clínico estava grudado na
066 #1 E: incluir como apoio), 067 #27 (enunciado quebrado: grau de Los Angeles) e 069 #28 (mais de uma
alternativa incorreta), 072 #15 (cita estudo ausente), 072 #32 e #38 (símbolos de painel), 076 #33
(destaques perdidos), 078 #6 e #23 (gabarito duvidoso: princípio da competência; 40 h dos médicos), 079 #1
(coluna sem o item 6), 080 #16 (figura do dente), 081 #14 (gabarito contradiz a #13), 082 #19 e #20
(tabela de idades grudada na #18), 083 #12 e 084 #20 (expressão em imagem), 088 #18 (quatro alternativas
certas) e 090 #37 (lei local de parcelamento).
