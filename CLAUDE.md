# CLAUDE.md — ZapVoice (ZapJords)

Regras do projeto para o Claude Code. Equivalente a `.antigravityrules` + `.agents/rules/` (o Antigravity continua usando os originais; ao mudar uma regra, atualize os dois lados).

## Idioma e estilo de resposta
- Responda sempre em **português do Brasil**; preserve termos técnicos e comandos em inglês.
- Vá direto à solução: sem saudações, introduções ou conclusões educadas.
- Ao sugerir alteração em arquivos (`.env`, `docker-compose.yml` etc.), mostre só o trecho alterado, nunca o arquivo inteiro.
- Leia só o contexto necessário (±20 linhas) quando a pergunta for sobre uma linha/função específica.

## Modo de operação (Rápido x Completo)
- Ao iniciar funcionalidade nova ou alteração sem o usuário ter dito o modo, **pergunte antes**: Modo Rápido (codar + testes unitários) ou Modo Completo (validação visual, recriação Docker e documentação).
- "Modo Rápido", "rápido" ou "apenas suba a atualização" ⇒ Modo Rápido: sem planos extensos, sem `--force-recreate`, sem prints de browser (salvo pedido); só cria/atualiza testes (`pytest` no backend, `vitest` no frontend) e relata o resultado.
- Modo Completo ⇒ use a skill local `validar-alteracoes`.
- Tarefa que é só subir/reiniciar containers (sem alterar código): basta confirmar que os serviços subiram e respondem.
- **Sempre que alterar código, atualize os containers afetados** (em qualquer modo, sem pedir autorização): skill global `atualizar-containers`. Aqui: `zapvoice_app` e `zapvoice_frontend` têm hot reload (confirmar nos logs); `zapvoice_worker` não tem → `docker restart zapvoice_worker`. Bancos/filas/storage não entram nisso.

## Autonomia no terminal
- Comandos de leitura/diagnóstico (`ls`, `cat`, `docker ps`, `docker logs`, `ngrok status`, `du -sh`) são livres.
- Peça autorização para comandos que deletem volumes, reiniciem bancos/filas/storage ou outros serviços Docker fora do fluxo de atualização após alteração de código, e para qualquer `git push`.
- **Nunca** mate processos globais do navegador (`taskkill /im chrome.exe`, `Stop-Process -Name chrome`, `killall`). Automação de browser roda headless, com perfil temporário (`--user-data-dir` exclusivo) e porta própria; finalize só o PID que você iniciou.

## Contexto do projeto
- ZapVoice + Chatwoot em Docker Swarm. Backend FastAPI (Python) em `backend/`, frontend React em `frontend/`, worker separado.
- Acesso de desenvolvimento: http://localhost:5176 — credenciais de teste em `.agents/rules/acesso-sistema.md`.
- Erros de Ngrok (ex.: `ERR_NGROK_105`): verifique `NGROK_AUTHTOKEN` no `.env` e se o serviço `ngrok` resolve o DNS do container alvo. Em erros de rede, consulte a documentação oficial antes de adivinhar configuração.

## Regras de negócio (`docs/BUSINESS_RULES.md`)
Use a skill local `regras-negocio`. Resumo: consulte o arquivo antes de criar/alterar lógica de negócio; regra documentada vence inferência do código; pergunta `- [ ]` relacionada bloqueia a implementação; dúvidas novas viram `- [ ] [NOVO] ...` e são avisadas ao usuário; nunca invente regra de negócio.

## Backend
- **Logs:** `from core.logger import logger`; registre início/marcos/fim de processos críticos; em `except`, `logger.error` com contexto (IDs, tipo de evento, erro original); mensagens claras em português; sem verbosidade em loops.
- **Exception handler global** em `main.py`: captura `Exception`, faz `logger.error` com método e path e retorna `500` com `{"detail": "Erro interno do servidor. Tente novamente mais tarde."}`. Nunca remover o handler de `RateLimitExceeded`. Erros intencionais continuam via `HTTPException`; todo erro retorna `{"detail": ...}`.
- **Dependências (`backend/requirements.txt`):** versão fixa ou mínima (`lib==1.0.0`), comentário explicando a utilidade, e reinstalar/atualizar o container depois.
- **Banco de dados:** toda tabela/coluna nova segue a skill global `migracao-banco` — script de migração `.py` em `backend/` ou `backend/scripts/`, registro em `docs/DATABASE_SCHEMA_LOG.md`, `auto_migrate` do `database.py` no startup, e informar no final se houve alteração de banco e qual script rodar.

## Segurança
- Rotas do dashboard exigem usuário autenticado e `client_id`; toda query filtra pelo `client_id` do contexto (anti-IDOR).
- Webhooks de vendas (Hotmart/Kiwify) usam apenas o **slug secreto** da URL, sem camadas extras de assinatura.
- Novos endpoints de integração abertos exigem API Key. Rate limit em login e disparo de mensagens.
- **`.env`:** todo `os.getenv("NOVA_VAR")` entra no `backend/.env.example` (valor de exemplo + comentário + `# [OBRIGATÓRIO]`/`# [OPCIONAL]`). Nunca commitar o `.env` real. Ao entregar, diga quais variáveis o usuário precisa preencher.
- Nunca exiba tokens/senhas reais em logs, respostas ou prints: use máscara (`sk-****1234`).
- Auditorias sob demanda: skills globais `auditoria-seguranca-inputs`, `auditoria-paginacao`, `auditoria-datas-fuso`, `auditoria-plataforma`.

## Frontend e UX
- Estilo Premium: Glassmorphism/Neon, sem estilos inline nem cores fora da paleta.
- Toda ação assíncrona tem estado de loading (spinner ou botão desativado) e feedback por toast (`toast.success`/`toast.error`).
- Toda ação de deletar abre popup de confirmação centralizado, com backdrop preto transparente, que **não** fecha ao clicar fora e tem só 1 botão de cancelar além da ação principal.

## Código e arquitetura
- **Imports** no topo, em 3 grupos separados por uma linha em branco: (1) stdlib, (2) bibliotecas externas, (3) módulos locais.
- **Limites:** backend 1.000 linhas, frontend 500 linhas por arquivo de produção (testes não contam). Se um arquivo passar do limite, alerte e pergunte antes de modularizar. Use a skill global `limites-codigo` (inclui backup em `backups_refactor/` antes da quebra).
- **Modularização:** mantenha barrels (`index.jsx`/`__init__.py`) para preservar imports; frontend separa hooks, componentes e utilitários; backend separa routers, schemas/models e services; sub-componente com lógica complexa ou >50 linhas vai para `components/`. O backup só é descartado após testes, reinício dos containers e confirmação de funcionamento. Arquivos de teste nunca são modularizados.

## Git, commits e release
- Repositório oficial: `https://github.com/aryarajalves/zap-voice-api-oficial-clone.git`. Não fazer push para outro remote sem autorização; confirme antes de qualquer push; nunca force push no branch principal.
- Commits em **Conventional Commits, em português do Brasil** (`feat|fix|chore|refactor|style|docs|test: descrição`), minúsculas, sem ponto final, título ≤72 caracteres, corpo em português se necessário, nunca "WIP".
- Antes de commit/push: skill global `pre-push-release`, que neste projeto roda `python scripts/release.py --no-docker` (ou `--build-docker --version X.Y.Z` se autorizado) e exibe o resultado de **todas** as etapas. Qualquer falha bloqueia o push.
- Mantenha o `README.md` atualizado (funcionalidades e versão) a cada alteração relevante.
- Limpeza da raiz antes do push: liste ao usuário e só então remova prints `.png`, `.log` e `.db` soltos. Nunca deletar código, testes ou `verify_system.py`; nunca `git clean -fd`.
- Após funcionalidade estável ou correção crítica, pergunte se o usuário quer gerar imagens no Docker Hub (skill local `deploy-docker-hub`).
