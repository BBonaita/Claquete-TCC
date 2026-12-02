# Claquete

Aplicativo de recomendação de filmes para grupos que considera os streamings
que o grupo assina no Brasil. Faz parte do TCC *"Recomendação de filmes para
grupos com restrição de disponibilidade em plataformas de streaming no Brasil"*
(Sistemas de Informação — UEMG).

## O que o app faz

| Tela | O que tem |
| --- | --- |
| Cadastro e login | Nome ou apelido, e-mail, senha, cidade, país, idioma e preferências (filmes/séries, áudio, casa/cinema). "Manter conectado" (cookie de sessão de 30 dias) e botão de conta de demonstração |
| Esqueci minha senha | Senha nova com o código enviado por e-mail (se o envio estiver configurado) ou com o código de recuperação mostrado no cadastro |
| Gêneros (1º acesso) | 13 gêneros para escolher, incluindo Dorama |
| Assistidos (1º acesso) | Grade de pôsteres para marcar o que já viu e gostou, com busca |
| Grupo | Quem vai assistir (você + convidados) e os streamings que vocês assinam |
| Avaliar | Notas de 1 a 5 estrelas para cada pessoa do grupo |
| Como o grupo decide | Filme/série, estratégia (média, menor infelicidade, maioria), filtro de streaming e quantidade |
| O filme de hoje | Recomendação principal, nota prevista para cada pessoa, outras opções e comparação das estratégias |
| Detalhes | Trailer, classificação indicativa, gêneros, duração, nota do público, sinopse, direção, elenco e onde assistir |
| Menu (☰) | Início, nova sessão, histórico de filmes, meus grupos, configurações, tema e sair |
| Histórico de filmes | Filmes que o grupo escolheu ("Vamos assistir este!"), com data e pessoas; dá para marcar como assistido |
| Meus grupos | Grupos salvos com as notas de cada pessoa, para usar de novo |
| Amigos | Achar outras contas pelo e-mail ou pelo código de amigo, pedidos de amizade; amigos entram no grupo com as notas da própria conta |
| Configurações | Perfil, tema noturno/dia, gêneros, assistidos, preferências, trocar senha, novo código de recuperação e desconectar os outros aparelhos |

## Como rodar

Precisa do Python 3.12 ou mais novo (publicação no Python 3.12; desenvolvimento e testes no 3.13).

```bash
python -m venv .venv
# Windows:      .venv\Scripts\activate
# Linux/macOS:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

O navegador abre em `http://localhost:8501`. Para testar rápido, toque em
**"Entrar com a conta de demonstração"**.

> Já tinha instalado a versão anterior? Rode `pip install -r requirements.txt`
> de novo: o app agora precisa do Streamlit 1.50 ou mais novo.

Enquanto a base real não for baixada, o app usa `data/exemplo/`, com filmes,
notas e streamings **inventados**.

### Dados reais

```bash
python scripts/baixar_movielens.py

# chave gratuita em https://www.themoviedb.org (Configurações > API)
# Windows (PowerShell):  $env:TMDB_API_KEY="sua_chave"
# Windows (cmd):         set TMDB_API_KEY=sua_chave
# Linux/macOS:           export TMDB_API_KEY="sua_chave"

python scripts/coletar_tmdb.py --limite 200   # teste rápido
python scripts/coletar_tmdb.py                # todos os filmes
```

A coleta traz título em português, pôster, sinopse, gêneros, duração, nota do
público, classificação indicativa no Brasil, direção, elenco, trailer e onde
assistir (assinatura, aluguel e compra). Quem já tinha rodado a versão antiga
do script pode rodar de novo: ele completa os filmes que faltam.

### Experimento do TCC

```bash
python scripts/rodar_experimento.py      # métricas por grupo, tabelas e gráficos
python scripts/testes_estatisticos.py    # Wilcoxon e Friedman
```

Resultados em `resultados/`. O protocolo está descrito em
`recomendador/avaliacao.py`. Não há participantes humanos, só dados públicos e
anonimizados (Resolução CNS nº 510/2016, art. 1º, parágrafo único).

#### Reproduzir os resultados da monografia

A versão usada no TCC está marcada com a etiqueta `v1.0-tcc` e já traz os
dados usados: a MovieLens `ml-latest-small` (gerada em 26/09/2018, licença do
GroupLens, que permite redistribuir nas mesmas condições) e o `data/tmdb_br.json`,
com a disponibilidade no Brasil coletada em 28/11/2026. Não é preciso baixar
nem coletar nada de novo (uma coleta nova traria a disponibilidade de outra data).

```bash
git clone --branch v1.0-tcc https://github.com/BBonaita/Claquete-TCC.git
cd Claquete-TCC
pip install -r requirements.txt
python scripts/rodar_experimento.py
python scripts/testes_estatisticos.py
```

Com a semente 42, `resultados/resultados_por_grupo.csv` sai igual ao do
repositório (SHA-256 começando com `93787e322525534f`).

### Testes

```bash
python -m pytest -q
```

## Organização do código

| Pasta / arquivo | Para que serve |
| --- | --- |
| `app.py` | Ponto de entrada: tema, login e qual tela mostrar |
| `interface/` | Telas (`telas_*.py`), peças visuais (`componentes.py`), cores e CSS dos temas (`estilo.py`) e navegação (`base.py`) |
| `recomendador/modelo.py` | Modelo individual: baseline + fatoração de matrizes (ALS) |
| `recomendador/agregacao.py` | Estratégias de grupo: média, menor infelicidade e maioria |
| `recomendador/grupo.py` | Junta modelo, agregação e filtro de streaming |
| `recomendador/preferencias.py` | Bônus para os gêneros favoritos (só no app, não no experimento) |
| `recomendador/usuarios.py` | Contas: cadastro, login com senha em hash (PBKDF2) e perfil |
| `recomendador/avaliacao.py` | Protocolo do experimento e métricas |
| `scripts/` | Baixar a MovieLens, coletar o TMDB, rodar o experimento, gerar a base de exemplo |
| `assets/logo-claquete.png` | Logo do app |

## Recuperação de senha por e-mail (opcional)

Sem configurar nada, a recuperação funciona com o **código de recuperação** que aparece
uma vez depois do cadastro (e pode ser gerado de novo em Configurações). Para o app
também mandar um código de 6 números por e-mail, crie `.streamlit/secrets.toml` (no
computador) ou cole o mesmo texto em **Settings → Secrets** no Streamlit Cloud:

```toml
[email]
servidor = "smtp.gmail.com"
porta = 465
usuario = "seuapp@gmail.com"
senha = "senha de app de 16 letras"
remetente = "Claquete <seuapp@gmail.com>"
```

No Gmail, a "senha de app" é criada em Conta Google → Segurança → Verificação em duas
etapas → Senhas de app. Nunca coloque essa senha no código nem no GitHub.

## Limitações desta versão

- **Séries e doramas**: aparecem nas preferências, mas as recomendações são só
  de filmes, porque a MovieLens só tem avaliações de filmes.
- **Horários de cinema**: não há uma fonte pública e gratuita de sessões dos
  cinemas do Brasil; a tela mostra a cidade da pessoa e avisa que os horários
  ainda não estão disponíveis.
- **Contas**: ficam num arquivo JSON local (`data/usuarios.json`), com a senha,
  os códigos e os tokens de sessão guardados só como hash. Use apenas dados de
  teste (LGPD). No Streamlit Community Cloud o disco é temporário: quando o app
  reinicia, as contas criadas lá (e as sessões) se perdem; a conta de
  demonstração é recriada sozinha.

## Créditos

Este produto usa a API do TMDB, mas não é endossado nem certificado pelo TMDB.
Os dados de onde assistir são fornecidos pelo JustWatch. Avaliações: MovieLens,
GroupLens Research (Harper; Konstan, 2015).
