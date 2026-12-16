---
name: deploy-docker-hub
description: >-
  Use esta skill no ZapVoice quando o usuário pedir para gerar ou publicar
  imagens Docker de produção (backend e worker) no Docker Hub, subir nova
  versão de imagem, ou após finalizar funcionalidade estável/correção crítica
  (nesse caso, apenas pergunte se ele deseja gerar as imagens). Cobre a regra
  de versionamento do 10 e a sincronia dos arquivos de versão.
---

# Deploy de imagens no Docker Hub

Equivale a `.agents/rules/deploy-docker-hub.md` e à seção Docker de `repositorio-github.md`.

**Sempre pergunte antes** de gerar e enviar imagens; push para o Docker Hub é publicação.

## Versão (regra do 10)
- Descubra a última versão nos arquivos de versão e nas tags existentes (não confie em número fixo na regra; `frontend/package.json` e `backend/main.py` podem divergir: alinhe-os).
- Incremente o último dígito; ao chegar a 10, zere e some 1 à esquerda (`3.5.9` → `3.6.0`).
- Proibido usar `:latest`; só tags imutáveis `X.Y.Z`.

## Sincronizar antes do build
Atualize a versão em:
- `backend/main.py` (variável `version`)
- `frontend/package.json` (`version`)
- `README.md`
- `docker/docker-compose-producao.yml` (tags das imagens)

## Build e push
Preferencialmente pelo script oficial (que também compila o frontend com `npm run build`):
```bash
python scripts/release.py --build-docker --version X.Y.Z
```
Manual, se necessário (repositório `aryalvesfernandes/zapvoice`, ambos os serviços são obrigatórios):
```bash
docker build -t aryalvesfernandes/zapvoice:backend-X.Y.Z -f docker/Dockerfile.api .
docker build -t aryalvesfernandes/zapvoice:worker-X.Y.Z -f docker/Dockerfile.worker .
docker push aryalvesfernandes/zapvoice:backend-X.Y.Z
docker push aryalvesfernandes/zapvoice:worker-X.Y.Z
```

## Relatório
Informe a versão gerada, as tags enviadas e os arquivos de versão atualizados.
