---
name: regras-negocio
description: >-
  Use esta skill no ZapVoice antes de criar funcionalidade nova ou alterar
  lógica de negócio (ciclos, disparos, funnels, permissões, planos PRO/LITE,
  integrações W-API ou plataformas externas), e sempre que surgir dúvida de
  regra de negócio ou o usuário responder uma pergunta pendente. Consulta e
  atualiza docs/BUSINESS_RULES.md.
---

# Regras de negócio (`docs/BUSINESS_RULES.md`)

Equivale a `.agents/rules/consultar-business-rules.md` e `atualizar-business-rules.md`.

## Antes de codar
1. Leia `docs/BUSINESS_RULES.md` (busque a seção relevante) quando a tarefa envolver funcionalidade nova, lógica de negócio existente, integração com W-API/plataformas externas ou qualquer decisão do domínio.
2. Regra documentada tem prioridade sobre qualquer inferência feita a partir do código.
3. Se houver pergunta em aberto `- [ ]` ligada à tarefa, avise o usuário e aguarde a resposta antes de implementar.

## Durante a implementação
4. Decisão que depende do dono do projeto (limites, comportamento esperado, integrações, políticas) e não está no arquivo: **não invente**. Registre na seção mais relevante:
   ```markdown
   - [ ] [NOVO] <pergunta clara e objetiva>
   ```
   Se a decisão muda o comportamento do sistema, pergunte ao usuário antes de implementar.

## Ao responder
5. Se adicionou perguntas, termine a resposta com:
   ```
   > 📋 **Perguntas novas adicionadas ao BUSINESS_RULES.md:** <lista resumida>
   ```
6. Quando o usuário responder, troque `- [ ]` por `- [x]` e registre a resposta logo abaixo da pergunta.
