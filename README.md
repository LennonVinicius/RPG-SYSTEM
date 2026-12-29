# Bebox RPG

Central web local para RPG presencial. Backend Python; controle privado por notebook/tablet e exibições independentes para mapa, loja, ambiente, diálogos, combate e documentos. Miniaturas 3D e dados físicos; IA opcional e sem APIs pagas obrigatórias.

**Estado:** fundação em construção; nenhuma funcionalidade ou modelo homologado.

Veja `docs/architecture.md` e `docs/routes.md` para os contratos propostos. O repositório é público: não versionar segredos da campanha, credenciais, fichas privadas, bancos de dados, gravações ou materiais sem licença.

## Experimentar no computador (Windows)

Baixe a branch `feat/f01-python-foundation`, extraia e abra PowerShell na pasta do projeto. Instale Python 3.13 antes de executar.

```powershell
py -3.13 scripts/dev.py setup
.\.venv\Scripts\python.exe -m scripts.preview
```

O iniciador abre o operador real com quatro personagens fictícios, mapa, loja, missão e documento. Não usa Ollama, APIs de IA, campanha privada nem banco padrão. Copie os links TV/projetor do terminal; no operador clique Jogar campanha. Para ensaiar combate, encerre com Ctrl+C e execute `.\.venv\Scripts\python.exe -m scripts.preview --combat`. Cada execução usa um banco novo em data/ensaio-*; nenhuma base existente é apagada. Restrito a 127.0.0.1:8765; mantenha o terminal aberto. CI do iniciador e teste físico pendentes; não é versão final. No Linux/macOS com Python 3.13, use python3.13 para setup e .venv/bin/python -m scripts.preview.

## Entrada principal

Sem o build do frontend de jogo, a raiz `/` abre o controle da mesa (`/operator/desk`), não o catálogo de ferramentas. Se ainda não houver partida autorizada, clique em Abrir mesa de teste no próprio painel. A preparação privada permanece em `/studio`. No Linux, com dependências instaladas: `.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 0`. Abra a URL informada no terminal. A mesa de teste possui dados fictícios reais no banco; imagens definitivas devem ser cadastradas separadamente.


## Frontend unificado (Figma + Lovable)

A branch de integração inclui a interface de jogo em `frontend/game`. Com Node 22.12+ (recomendado Node 24), instale e compile uma vez:

```bash
cd frontend/game
npm ci
npm run build
cd ../..
```

Em seguida, na raiz do repositório, em Linux/macOS com Python 3.13:

```bash
python3.13 scripts/dev.py setup
.venv/bin/python scripts/dev.py init-db
.venv/bin/python scripts/dev.py start
```

A página `http://127.0.0.1:8000/` abre o menu de jogo quando existe o build; sem ele, a mesa real continua em `/operator/desk`.

- **Jogar → Abrir mesa real**: usa o backend Python e permite retomar uma sessão pareada ou iniciar um ensaio fictício. Os botões TV/projetor abrem as visualizações públicas reais.
- **Campanhas**: caderno de planejamento persistido no SQLite, com recorte de imagens, cadastros especializados, áudio e sessão de preparação. Ainda não sincroniza automaticamente com o mundo de execução do motor. A biblioteca compartilhada fica dentro da configuração da campanha.
- **Preparar campanha real**: abre o estúdio existente do backend, sem compartilhar estado privado com as telas.
- O ensaio ilustrado reaproveita as artes importadas (quando o build está disponível), incluindo mapa da taverna aprovado somente para o mundo fictício; a campanha real deve ter suas próprias artes aprovadas.

Não é necessário manter o servidor Node ligado durante a sessão. A API, autenticação do operador, projeções públicas, dados e regras permanecem no backend.

### Atualização do caderno de campanha

Veja [matriz sem spoilers e comandos de atualização](docs/development/biblia-integration.md). A migração 0035 acrescenta o armazenamento privado do caderno e da biblioteca de áudio, mantendo as partidas anteriores.

### Palco cinematográfico e mapa físico

Leia o [estudo de referência e guia de operação](docs/development/scene-stage-study.md).
No cadastro da cena, **Ambiente e saídas** aceita MP4/WebM locais e
perfis visuais independentes. Na sessão, use **Ampliar palco**, **Atmosfera**
e **Névoa / escala**. Os vídeos ficam na pasta adjacente ao banco
`<nome-do-banco>.videos`, que precisa acompanhar backups. As saídas
continuam locais e não precisam de OBS ou de outro VTT.

**P1:** use Mapa superior no cadastro para agrupar locais; na mesa, use
zoom/arraste privado e **Enviar visão** (bloqueado com zoom em mapa
calibrado), Locais e Rotas para navegação por destinos, **Telas → Transição**
e **Mixer** para volumes e efeitos rápidos. Veja o guia de operação P1
no [estudo do palco e mapa](docs/development/scene-stage-study.md).
