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

A raiz `/` abre o controle da mesa (`/operator/desk`), não o catálogo de ferramentas. Se ainda não houver partida autorizada, clique em Abrir mesa de teste no próprio painel. A preparação privada permanece em `/studio`. No Linux, com dependências instaladas: `.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 0`. Abra a URL informada no terminal. A mesa de teste possui dados fictícios reais no banco; imagens definitivas devem ser cadastradas separadamente.
