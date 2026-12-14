# Arquitetura inicial

Proposta: monólito modular Python/FastAPI, SQLite, SQLAlchemy, frontend React/TypeScript e WebSocket. Não há dependências instaladas ou servidor implementado neste commit.

## Responsabilidades
- Backend: autoridade sobre regras, ações, inventários, percepções, memória, eventos e estado do mundo.
- IA: adaptadores opcionais para LLM, STT e TTS; respostas propostas e validadas, sem escrita direta no banco.
- Interface: controlador privado e telas públicas independentes, sincronizadas por sessão. Nunca enviar segredos às telas públicas.
- Materiais: importar imagens estáticas, retratos, áudio, mapas, cartas e modelos 3D. Sem geração de vídeo obrigatória.

## Configurações
1. Notebook controlador + TV + projetor.
2. Tablet + mapas impressos, com servidor local acessível pela rede.
3. Notebook controlador + projetor.

## Hardware e custos
Priorizar CPU Ryzen 5 4600G, 16 GB RAM, vídeo integrado. Avaliar Qwen, Whisper, Kokoro e Piper por latência, memória, qualidade em português e licenças. Sem API paga obrigatória; modo manual sempre disponível.

## Estado e percepção
Separar fatos do mundo de crenças individuais. Furtos não percebidos alteram inventários sem revelar a ação ao NPC. Ações livres devem passar por resolução e validação. Dados físicos e movimentação por áreas conforme regras a validar.

## Privacidade
Repositório público: dados reais de campanha e assets pessoais ficam locais e fora do Git. Controle privado e modo operador sem spoilers deverão ser separados. Autenticação e projeções públicas de dados serão implementadas antes de exposição na rede.
