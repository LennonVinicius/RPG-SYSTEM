# Primeiro teste presencial — roteiro de homologação
Objetivo: testar uma mesa descartável, sem segredos da campanha real, sem API de IA, sem ElevenLabs. Não é uma versão final. A branch feat/f01-python-foundation e PR #1 permanecem em desenvolvimento.
 
## Instalar no Windows
Pré-requisitos: Git, Python 3.13 e acesso à internet para instalar dependências. Em PowerShell:
```powershell
git clone --branch feat/f01-python-foundation https://github.com/LennonVinicius/RPG-SYSTEM.git
cd RPG-SYSTEM
py -3.13 scripts/dev.py setup
py -3.13 scripts/dev.py init-db
py -3.13 scripts/dev.py test
py -3.13 scripts/dev.py start
```
Abra http://127.0.0.1:8000/master no navegador. Após criar o pareamento, abra /studio para selecionar ou criar mundo de teste. Não use banco real nem dados privados. Se a pasta já existir, não clone por cima; confira branch e alterações locais antes de atualizar. Node 22 é necessário apenas para testes JS, não para executar a aplicação.
 
## Primeira rodada (manual, sem IA)
- Parear TV e projetor em janelas separadas. Publicar uma cena em uma saída, manter outra oculta.
- Criar mundo de teste e iniciar sessão narrativa. Cadastrar dois personagens de teste e fichas, sem dados reais.
- Criar local e entrar. Posicionar miniaturas por áreas; publicar somente áreas escolhidas.
- Usar o comércio de teste, diálogo manual e ação livre; registrar percepção seletiva.
- Iniciar combate, lançar dados físicos, usar reação, dano, recuperação com PH e repetição seletiva inicial. Confirmar que o histórico e saúde correspondem aos dados.
- Testar cooperação e competição em /studio/group-tests.
- Revelar um documento e imprimir pelo navegador. Verificar que conteúdo oculto não aparece.
- Emitir acesso de operador e abrir em perfil de navegador independente; liberar apenas fala atual, publicar e ocultar. Não entregar credencial do mestre.
- Encerrar sessão, reiniciar servidor e conferir fichas, relógio, missões e inventário. Fazer backup do banco de teste para um arquivo novo.
 
## Configurações físicas a conferir separadamente
1. Notebook + TV + projetor: selecionar perfil `tv_projector`, usar monitores estendidos (não duplicados), TV para cena e narração; projetor apontado para a mesa como chão. Abrir F2, escolher rotação e margem, exibir padrão, medir referência de 200 unidades e ajustar o equipamento; entrar em tela cheia e fechar painel. Publicar mapa no projetor e narração na TV; verificar que a narração não altera o chão. Conferir encaixe e espaço para bases físicas, legibilidade e ausência de miniaturas digitais.
2. Mapas impressos + tablet: selecionar `printed_tablet`. Imprimir mapa revelado em A4, usar miniaturas e painel restrito no tablet via LAN confiável experimental. Verificar que o jogo guiado não exige saída de TV/projetor. Tablet controlador completo e escala métrica ainda pendentes.
3. Notebook + projetor sem TV: selecionar `projector_only`, manter chão e ler narração no controlador. Quando desejado, alternar temporariamente para cinema pelo F2, publicar cena e depois restaurar chão e republicar mapa. Verificar que nenhuma TV é necessária.
 
A execução padrão é loopback, sem acesso LAN. Para ensaio LAN confiável, seguir docs/development/f03-displays.md; não expor à internet. Testar operador em perfil/dispositivo separado, sem acesso ao computador do mestre. IA e voz são opcionais e devem ser homologadas separadamente. O modo local sem IA não gera falas automaticamente: mestre externo ou humano fornece a narrativa. Não considerar estas etapas aprovadas até executar e registrar resultados.
 
## Evidência por cenário
Registrar data, commit, configuração física, versão do Python, navegador, PASS/FAIL/BLOQUEADO, passos de reprodução, erro, consumo de RAM e observações. Não inserir nomes, segredos, tokens nem gravações reais no Git público. Registrar também dimensões físicas úteis da mesa, resolução do projetor, comprimento medido da referência, margem, rotação e espaço das miniaturas. A próxima etapa após a rodada curta é corrigir os bloqueadores e preparar o ensaio integral de cinco horas.

## Ensaio de recuperação
No banco sintético, criar uma ação pendente e um backup pela central privada /studio/recovery. Recuperar em arquivo novo com o servidor parado; selecionar o arquivo por BEBOX_DATABASE, reiniciar, emitir novos pareamentos e vincular o mesmo mundo. Verificar ação pendente, relógio, fichas, documentos, combate e dados audiovisuais armazenados. Os tokens anteriores devem falhar no banco restaurado. O banco original deve permanecer intacto. Ver docs/development/f15-recovery.md.
