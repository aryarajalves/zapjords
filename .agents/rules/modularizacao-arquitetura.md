---
trigger: always_on
---

# Regra de Modularização e Arquitetura

Ao realizar refatorações ou expansões do sistema, a organização de arquivos deve seguir um padrão modular para evitar o acúmulo de lógica em arquivos únicos.

**Diretrizes de Modularização:**
0. **Backup Obrigatório Pré-Refatoração:** Antes de iniciar qualquer refatoração, quebra de arquivo ou modularização, o agente DEVE obrigatoriamente criar uma cópia de backup do(s) arquivo(s) original(is) intacto(s) (ou garantir ponto de restauração seguro/backup em pasta dedicada), garantindo rollback imediato em caso de qualquer imprevisto.
1. **Pontos de Entrada (Barrels):** Ao quebrar um arquivo grande em uma pasta, mantenha um arquivo `index.jsx` (ou `__init__.py`) que atue como o exportador principal, mantendo a compatibilidade com os imports existentes no restante do projeto.
2. **Separação de Preocupações:**
   - **Frontend:** Separe a lógica de estado (Hooks customizados), a renderização (Componentes) e os utilitários em arquivos distintos.
   - **Backend:** Separe as rotas (Routers), os modelos de dados (Schemas/Models) e a lógica de negócio (Services).
3. **Proibição de Componentes Aninhados:** Não defina sub-componentes dentro do mesmo arquivo se eles possuírem lógica complexa ou mais de 50 linhas de código. Extraia para a pasta `components/`.
4. **Descarte do Backup:** O backup só pode ser removido após validação completa com testes unitários, reinício dos containers e confirmação explícita de funcionamento.
5. **Relatório de Códigos Acima do Limite:** Sempre que concluir a modularização de um arquivo, informe apenas os arquivos de produção que ainda estejam **acima do limite permitido** (> 1.000 linhas no backend ou > 500 linhas no frontend), mantendo o usuário informado sem alertas desnecessários para arquivos dentro do limite.
6. **Exclusão de Arquivos de Teste:** Arquivos de testes (ex: `*.test.jsx`, `*.test.js`, `*.spec.jsx`, `test_*.py` ou diretórios `tests_unit/`, `tests_e2e/`, `tests/`) **NÃO** entram em refatoração ou modularização e **NÃO** devem ser incluídos em relatórios de limite de linhas. Arquivos de teste contêm múltiplos cenários, mocks e asserts que justificam tamanhos maiores e devem ser preservados sem quebra estrutural desnecessária.

Isso mantém a base de código limpa, escalável, fácil de navegar e 100% segura contra perda acidental de lógica.
