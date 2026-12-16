---
name: validar-alteracoes
description: >-
  Use esta skill no ZapVoice ao concluir alteração de código Python, mecânica
  nova ou interface frontend no Modo Completo (ou quando o usuário pedir para
  validar, testar, reiniciar containers ou provar que está funcionando):
  reinício com --force-recreate, checagem de conectividade, logs do docker,
  testes pytest/vitest listados um a um, smoke test, prints antes/depois e
  relatório [OK]. Não use no Modo Rápido.
---

# Validação de alterações (Modo Completo)

Equivale a `.agents/rules/automacao-reinicio.md`, `validacao-testes.md`, `integridade-visual.md`, `acesso-sistema.md` e `preservar-processos-usuario.md`.

**Exceção:** se a tarefa for só subir/reiniciar containers sem alterar código, basta subir e confirmar que os serviços respondem nas portas. Pule o resto.

## 1. Antes de mexer no frontend
- Capture um print **antes** da tela afetada (Playwright headless, perfil temporário, ou o browser embutido).

## 2. Reinício dos serviços
- Reinicie os serviços afetados com `--force-recreate` (limpa cache e garante a versão nova).
- Valide a porta com `curl -I` (ou abrindo a página) — o reinício só conta se o serviço estiver online.
- Anexe `docker logs --tail 20 <container>` de cada container reiniciado e **liste quais containers foram reiniciados**.

## 3. Testes
- Backend: `pytest -v` em `backend/tests_unit/` (e `backend/tests_e2e/` quando pertinente). Frontend: `vitest`.
- **Liste cada teste nominalmente com PASSED/FAILED**. Proibido apresentar só "X passed".

## 4. Smoke test e fluxo
- Acesse http://localhost:5176 com as credenciais de teste de `.agents/rules/acesso-sistema.md` (não as repita na resposta).
- Confirme status 200 e ausência de tela branca.
- Faça o happy path completo da tela afetada (ex.: preencher e clicar em Avançar) e descreva: "Acessei X, cliquei em Y, validei que Z".
- Listas dinâmicas (ex.: templates) não podem estar vazias indevidamente; chamadas de API na aba Network devem retornar 200. Valide o estado no banco se necessário.

## 5. Integridade visual
- Print **depois** da alteração; se o layout mudou, mostre antes e depois.
- Confira Glassmorphism/Neon, sem estilos inline nem cores fora da paleta; popups centralizados, com backdrop, sem fechar por clique externo.

## Regras de browser
- Nunca mate o Chrome do usuário (`taskkill /im chrome.exe`, `Stop-Process -Name chrome`, `killall`). Rode headless, com `--user-data-dir` temporário e porta própria, e finalize só o PID que você iniciou.
- Não deixe prints/logs soltos na raiz; use a pasta de rascunho ou apague depois.

## Relatório final (obrigatório)
```
[CAMINHO-IMAGEM] do estado final
[OK] Containers reiniciados: <lista>
[OK] Frontend acessível e funcional
[OK] Testes aprovados (lista nominal de 1 em 1)
[OK] Sem erros críticos nos logs (docker logs)
```
Dizer que "está funcionando" sem prova visual ou log de execução não é aceito.
