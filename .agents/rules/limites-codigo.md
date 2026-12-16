---
trigger: always_on
---

# Regra de Limites de Código (Clean Code)

Para garantir que o projeto permaneça manutenível e que o agente consiga processar os arquivos sem perder o contexto, estabelecemos limites rígidos de tamanho de arquivo.

**Limites Obrigatórios:**
1. **Backend (Python):** Nenhum arquivo deve ultrapassar **1.000 linhas**.
2. **Frontend (React/JSX):** Nenhum arquivo deve ultrapassar **500 linhas**.

**Ações ao ultrapassar o limite:**
- Apenas alerte o usuário quando um arquivo de produção **ultrapassar de fato** o limite permitido (> 1.000 linhas no backend ou > 500 linhas no frontend). Arquivos dentro do limite não precisam de alerta preventivo.
- Se uma nova funcionalidade fizer um arquivo ultrapassar esses limites (ou se o arquivo já estiver acima do limite), você **DEVE obrigatoriamente alertar o usuário e perguntar antes** se ele deseja realizar a modularização (quebra do arquivo) antes de prosseguir com a implementação.
- Ao propor a modularização, priorize a extração de componentes (frontend) e serviços/utilitários (backend) para arquivos separados.
- Aguarde a confirmação do usuário antes de realizar a quebra estrutural.
- **Backup Obrigatório:** Uma vez aprovada pelo usuário, crie obrigatoriamente uma cópia de segurança (backup) dos arquivos originais antes de qualquer modificação, assegurando possibilidade de restauração imediata.

**🚫 Exceção Importante - Arquivos de Teste:**
- **Arquivos de teste NÃO são para fazer refatoração nem modularização.**
- Nenhum arquivo de teste (`*.test.jsx`, `*.test.js`, `*.spec.jsx`, `*.spec.js`, `test_*.py` ou localizados em pastas de teste) deve ser incluído em alertas vermelhos de refatoração ou filas de quebra modular. Testes contêm múltiplos cenários, casos de borda e mocks intencionalmente agrupados para validação da aplicação e devem ser mantidos íntegros.
- A regra de limites e modularização aplica-se **exclusivamente a arquivos de código de aplicação / produção** (rotas, componentes, hooks, modelos, telas e serviços).

Isso evita a criação de "Arquivos Monolíticos" que são difíceis de testar e debugar, mantendo o usuário no controle do fluxo de refatoração com segurança total.

