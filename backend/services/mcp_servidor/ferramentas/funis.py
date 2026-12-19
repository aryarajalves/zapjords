"""
Ferramentas MCP de funis (funis:ler / funis:criar).
Reaproveitam routers/funnels.py. O funil criado pelo MCP nasce SEM gatilhos
(palavra-chave / nova conversa) para não disparar mensagens automaticamente:
o usuário ativa os gatilhos pelo painel depois de revisar.
"""
from datetime import datetime, timezone
from typing import Annotated, List, Optional

from pydantic import Field
from mcp.server.mcpserver import Context

from core.logger import setup_logger
from core.permissions import require_feature, require_premium, require_user
from services.utils.phone_utils import normalize_phone
from ..executor import executar, chamar, carregar_usuario, serializar
from ..funil_resumo import resumir_passos
from ..funil_simplificado import Passo, converter_para_grafo, templates_usados

logger = setup_logger("McpFunis")


def _resumo_funil(dados: dict, incluir_passos: bool) -> dict:
    """Formato enxuto do funil + resumo legível dos passos."""
    resumo = resumir_passos(dados.get("steps"))
    item = {
        "id": dados.get("id"),
        "nome": dados.get("name"),
        "descricao": dados.get("description"),
        "etiqueta": dados.get("tag"),
        "ativo": dados.get("is_active"),
        "arquivado": dados.get("is_archived"),
        "gatilho_palavra_chave": dados.get("trigger_phrase"),
        "gatilho_ativo": dados.get("is_trigger_active"),
        "gatilho_nova_conversa": dados.get("trigger_on_new_conversation"),
        "criado_em": dados.get("created_at"),
        "atualizado_em": dados.get("updated_at"),
        "formato": resumo["formato"],
        "total_passos": resumo["total_passos"],
    }
    if incluir_passos:
        item["passos"] = resumo["passos"]
    return item


async def listar_funis(
    ctx: Context,
    arquivados: Annotated[bool, Field(description="Listar os funis arquivados em vez dos ativos")] = False,
    pular: Annotated[int, Field(ge=0, description="Registros a pular (paginação)")] = 0,
    limite: Annotated[int, Field(ge=1, le=100, description="Itens por página (máx. 100)")] = 50,
) -> dict:
    """Lista os funis com nome, gatilhos e quantidade de passos. Escopo: funis:ler."""
    import schemas
    from routers.funnels import list_funnels

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_feature("funnels")(current_user=user)
        funis = await chamar(list_funnels, db, auth, user, skip=pular, limit=limite, is_archived=arquivados)
        dados = serializar(funis, List[schemas.Funnel])
        return {"itens": [_resumo_funil(f, incluir_passos=False) for f in dados], "pular": pular, "limite": limite}

    return await executar(ctx, "listar_funis", "funis:ler", acao)


async def ver_funil(
    ctx: Context,
    funil_id: Annotated[int, Field(ge=1, description="ID do funil")],
    incluir_grafo_bruto: Annotated[bool, Field(description="Também devolver o JSON original dos passos")] = False,
) -> dict:
    """Mostra um funil com o resumo legível de cada passo e suas saídas. Escopo: funis:ler."""
    import schemas
    from routers.funnels import read_funnel

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_user(current_user=user)
        funil = await chamar(read_funnel, db, auth, user, funnel_id=funil_id)
        dados = serializar(funil, schemas.Funnel)
        item = _resumo_funil(dados, incluir_passos=True)
        if incluir_grafo_bruto:
            item["passos_brutos"] = dados.get("steps")
        return item

    return await executar(ctx, "ver_funil", "funis:ler", acao)


async def criar_funil_simplificado(
    ctx: Context,
    nome: Annotated[str, Field(min_length=1, max_length=120, description="Nome do funil (único na empresa)")],
    passos: Annotated[List[Passo], Field(min_length=1, max_length=50, description=(
        "Lista linear de passos. Tipos: mensagem {texto}, espera {quantidade, unidade}, "
        "template {nome_template, idioma}, midia {url, tipo_midia, legenda}, "
        "botoes {texto, botoes:[{texto, passos}], passos_se_responder_texto} (sempre o último da lista)."
    ))],
    descricao: Annotated[Optional[str], Field(max_length=500, description="Descrição interna")] = None,
    etiqueta: Annotated[Optional[str], Field(max_length=60, description="Etiqueta para organizar o funil")] = None,
) -> dict:
    """
    Cria um funil a partir de uma lista simples de passos, convertendo para o grafo
    do construtor visual. O funil é criado sem gatilhos automáticos. Escopo: funis:criar.
    """
    import models
    import schemas
    from routers.funnels import create_funnel

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        await require_feature("funnels")(current_user=user)

        grafo = converter_para_grafo(passos)

        avisos = []
        for nome_tpl in templates_usados(passos):
            existe = db.query(models.WhatsAppTemplateCache.id).filter(
                models.WhatsAppTemplateCache.client_id == auth.client_id,
                models.WhatsAppTemplateCache.name == nome_tpl,
            ).first()
            if not existe:
                avisos.append(f"Template '{nome_tpl}' não encontrado no cache local: confirme o nome antes de usar o funil.")

        payload = schemas.FunnelCreate(
            name=nome.strip(), description=descricao, steps=grafo, tag=etiqueta,
            trigger_phrase=None, is_trigger_active=False, trigger_on_new_conversation=False,
            is_active=True, is_archived=False,
        )
        funil = await chamar(create_funnel, db, auth, user, funnel=payload)
        dados = serializar(funil, schemas.Funnel)
        item = _resumo_funil(dados, incluir_passos=True)
        item["avisos"] = avisos
        item["observacao"] = "Funil criado sem gatilhos automáticos. Revise no construtor visual e ative pelo painel."
        return item

    return await executar(ctx, "criar_funil_simplificado", "funis:criar", acao)


async def disparar_funil(
    ctx: Context,
    funil_id: Annotated[int, Field(ge=1, description="ID do funil a ser disparado")],
    telefone: Annotated[str, Field(min_length=8, max_length=30, description="Telefone do contato com DDI/DDD (ex.: 5511999999999)")],
    nome_contato: Annotated[Optional[str], Field(max_length=120, description="Nome do contato (opcional; se omitido usa o nome da conversa ou o telefone)")] = None,
    conversa_id: Annotated[Optional[int], Field(ge=1, description="ID da conversa no Chat (opcional; se omitido tenta localizar pelo telefone)")] = None,
    permitir_duplicado: Annotated[bool, Field(description="Se True, permite iniciar mesmo se este funil já estiver ativo para o contato")] = False,
) -> dict:
    """
    Inicia imediatamente a execução de um funil existente para um contato específico,
    respeitando bloqueios e isolamento por empresa. Escopo: funis:disparar.
    """
    from fastapi import HTTPException
    import models

    async def acao(db, auth):
        user = carregar_usuario(db, auth)
        await require_premium(current_user=user)
        await require_feature("funnels")(current_user=user)

        tel = normalize_phone(telefone)
        if not tel or len(tel) < 8:
            raise HTTPException(status_code=400, detail="Telefone inválido. Informe com DDI e DDD (ex.: 5511999999999).")

        funil = db.query(models.Funnel).filter(
            models.Funnel.id == funil_id,
            models.Funnel.client_id == auth.client_id,
        ).first()
        if not funil:
            raise HTTPException(status_code=404, detail=f"Funil #{funil_id} não encontrado nesta empresa.")
        if getattr(funil, "is_archived", False):
            raise HTTPException(status_code=400, detail=f"O funil '{funil.name}' está arquivado e não pode ser disparado.")
        if getattr(funil, "is_active", True) is False:
            raise HTTPException(status_code=400, detail=f"O funil '{funil.name}' está inativo e não pode ser disparado.")

        if not permitir_duplicado:
            ativo = db.query(models.ScheduledTrigger).filter(
                models.ScheduledTrigger.client_id == auth.client_id,
                models.ScheduledTrigger.funnel_id == funil_id,
                models.ScheduledTrigger.contact_phone == tel,
                models.ScheduledTrigger.status.in_(["queued", "processing", "paused_waiting_delivery", "suspended"]),
            ).first()
            if ativo:
                raise HTTPException(
                    status_code=409,
                    detail=f"Este funil já está em execução para o contato {tel} (disparo #{ativo.id}, status: {ativo.status}).",
                )

        conversa = None
        if conversa_id is not None:
            conversa = db.query(models.ChatConversation).filter(
                models.ChatConversation.id == conversa_id,
                models.ChatConversation.client_id == auth.client_id,
            ).first()
            if not conversa:
                raise HTTPException(status_code=404, detail=f"Conversa #{conversa_id} não encontrada nesta empresa.")
        else:
            conversa = db.query(models.ChatConversation).filter(
                models.ChatConversation.client_id == auth.client_id,
                models.ChatConversation.phone == tel,
            ).order_by(models.ChatConversation.id.desc()).first()

        nome_final = (
            (nome_contato or "").strip()
            or (conversa.contact_name if conversa and conversa.contact_name else "")
            or tel
        )
        conv_id_str = str(conversa.id) if conversa else ""

        trigger = models.ScheduledTrigger(
            client_id=auth.client_id,
            funnel_id=funil.id,
            conversation_id=conversa.id if conversa else None,
            status="queued",
            is_bulk=False,
            contact_phone=tel,
            contact_name=nome_final,
            skip_block_check=False,
            contacts_list=[{
                "id": conv_id_str,
                "meta": {"sender": {"name": nome_final, "phone_number": tel}},
            }],
            scheduled_time=datetime.now(timezone.utc),
        )
        db.add(trigger)
        db.commit()
        db.refresh(trigger)

        avisos = []
        enfileirado = False
        try:
            from rabbitmq_client import rabbitmq

            await rabbitmq.publish("zapvoice_funnel_executions", {
                "trigger_id": trigger.id,
                "funnel_id": funil.id,
                "contact_phone": tel,
            })
            trigger.status = "processing"
            db.commit()
            enfileirado = True
            logger.info(
                f"MCP disparar_funil: disparo #{trigger.id} do funil #{funil.id} "
                f"enfileirado para {tel} (client_id={auth.client_id})."
            )
        except Exception as pub_err:
            logger.error(
                f"MCP disparar_funil: erro ao publicar disparo #{trigger.id} do funil #{funil.id} "
                f"para {tel} (client_id={auth.client_id}): {pub_err}"
            )
            avisos.append("Disparo registrado com status 'queued', mas houve falha ao enviar para a fila imediata.")

        if conversa and enfileirado:
            try:
                db.add(models.ChatMessage(
                    conversation_id=conversa.id,
                    sender_type="system",
                    message_type="funnel_event",
                    content=f"🚀 Funil \"{funil.name}\" foi iniciado (via MCP)",
                    meta_data={"funnel_id": funil.id, "trigger_id": trigger.id, "source": "mcp"},
                    created_at=datetime.now(timezone.utc),
                ))
                db.commit()
            except Exception as msg_err:
                logger.warning(f"MCP disparar_funil: falha ao registrar evento no chat #{conversa.id}: {msg_err}")
                db.rollback()

        return {
            "trigger_id": trigger.id,
            "funil_id": funil.id,
            "funil_nome": funil.name,
            "telefone": tel,
            "nome_contato": nome_final,
            "conversa_id": conversa.id if conversa else None,
            "status": trigger.status,
            "enfileirado": enfileirado,
            "avisos": avisos,
        }

    return await executar(ctx, "disparar_funil", "funis:disparar", acao)


FERRAMENTAS = [listar_funis, ver_funil, criar_funil_simplificado, disparar_funil]
