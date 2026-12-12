from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
import socket
import time
from typing import Any, Dict, List, Optional

from sqlalchemy import event, func, text
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from core.logger import logger
import models
from schemas_domain.system_audit import UiAuditReportPayload


class _SqlQueryCollector:
    """Coleta contagem e duração de queries SQL executadas dentro de um bloco."""

    def __init__(self):
        self.timings_ms: List[float] = []

    @property
    def count(self) -> int:
        return len(self.timings_ms)

    @property
    def total_ms(self) -> float:
        return round(sum(self.timings_ms), 2)


@contextmanager
def _profile_sql(db: Session):
    collector = _SqlQueryCollector()
    bind = db.get_bind()
    engine = bind.engine if hasattr(bind, "engine") else bind

    def _before(conn, cursor, statement, parameters, context, executemany):
        conn.info.setdefault("_audit_q_start", []).append(time.perf_counter())

    def _after(conn, cursor, statement, parameters, context, executemany):
        stack = conn.info.get("_audit_q_start")
        if stack:
            elapsed_ms = (time.perf_counter() - stack.pop()) * 1000.0
            collector.timings_ms.append(elapsed_ms)

    event.listen(engine, "before_cursor_execute", _before)
    event.listen(engine, "after_cursor_execute", _after)
    try:
        yield collector
    finally:
        event.remove(engine, "before_cursor_execute", _before)
        event.remove(engine, "after_cursor_execute", _after)


def _classify_latency(ms: float) -> str:
    if ms < 100.0:
        return "fast"
    if ms <= 350.0:
        return "attention"
    return "slow"


def _compute_status(error_count: int, warning_count: int) -> str:
    if error_count > 0:
        return "critical"
    if warning_count > 0:
        return "warning"
    return "ok"


def _run_sql_profiler(db: Session, issues: List[Dict[str, Any]]) -> Dict[str, Any]:
    entities = [
        ("Usuários e Perfis", models.User),
        ("Clientes (Workspaces)", models.Client),
        ("Contatos / Leads", models.WebhookLead),
        ("Conversas do Chat", models.ChatConversation),
        ("Funis de Automação", models.Funnel),
        ("Disparos & Histórico", models.ScheduledTrigger),
        ("Integrações Webhook", models.WebhookIntegration),
        ("Kanban de Vendas", models.SalesDeal),
        ("Quadro de Tarefas", models.TaskBoardCard),
        ("Templates de E-mail", models.EmailTemplate),
    ]

    modules_perf: List[Dict[str, Any]] = []
    all_query_timings: List[float] = []

    for label, model_cls in entities:
        started = time.perf_counter()
        try:
            with _profile_sql(db) as col:
                count_val = int(db.query(func.count(model_cls.id)).scalar() or 0)
            elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
            query_ms = col.total_ms if col.count > 0 else elapsed_ms
            all_query_timings.extend(col.timings_ms or [elapsed_ms])
            speed = _classify_latency(query_ms)
            modules_perf.append({
                "name": label,
                "records": count_val,
                "queries": max(1, col.count),
                "duration_ms": query_ms,
                "speed": speed,
            })
            if speed == "slow":
                issues.append({
                    "severity": "warning",
                    "category": "Banco / SQL",
                    "section": label,
                    "message": f"Consulta em '{label}' levou {query_ms} ms ({count_val} registros).",
                    "recommendation": "Verifique índices de tabela e volume de dados históricos.",
                })
        except Exception as exc:
            logger.error(f"❌ [SYSTEM_AUDIT] Erro ao auditar tabela {label}: {exc}")
            db.rollback()
            issues.append({
                "severity": "error",
                "category": "Banco / SQL",
                "section": label,
                "message": f"Falha ao consultar '{label}': {str(exc)[:180]}",
                "recommendation": "Verifique se as migrações do banco foram aplicadas corretamente.",
            })

    total_queries = len(all_query_timings)
    avg_ms = round(sum(all_query_timings) / total_queries, 2) if total_queries else 0.0
    max_ms = round(max(all_query_timings), 2) if total_queries else 0.0
    return {
        "modules": modules_perf,
        "avg_db_query_ms": avg_ms,
        "max_db_query_ms": max_ms,
        "total_sql_queries": total_queries,
    }


def _check_tcp(host: str, port: int, timeout: float = 1.5) -> tuple[bool, float, str]:
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            elapsed = round((time.perf_counter() - started) * 1000.0, 2)
            return True, elapsed, ""
    except Exception as exc:
        elapsed = round((time.perf_counter() - started) * 1000.0, 2)
        return False, elapsed, str(exc)


def _run_integration_checks(db: Session, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    integrations: List[Dict[str, Any]] = []

    # 1. Banco de dados (SELECT 1 + savepoint rollback)
    db_dialect = (db.get_bind().dialect.name or "database").upper()
    t0 = time.perf_counter()
    try:
        db.execute(text("SELECT 1")).scalar()
        with db.begin_nested():
            db.execute(text("SELECT 1"))
        db_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        integrations.append({
            "name": f"Banco de Dados ({db_dialect})",
            "status": "ok",
            "detail": f"Conectado e respondendo em {db_ms} ms.",
        })
    except Exception as exc:
        logger.error(f"❌ [SYSTEM_AUDIT] Erro no health check do banco: {exc}")
        integrations.append({
            "name": f"Banco de Dados ({db_dialect})",
            "status": "error",
            "detail": "Falha ao executar consulta de saúde no banco.",
        })
        issues.append({
            "severity": "error",
            "category": "Integração",
            "section": f"Banco de Dados ({db_dialect})",
            "message": f"Falha de conexão com o banco: {str(exc)[:180]}",
            "recommendation": "Verifique se o contêiner do PostgreSQL está ativo e acessível.",
        })

    # 2. RabbitMQ
    rabbit_host = os.getenv("RABBITMQ_HOST", "zapvoice-rabbit")
    rabbit_port = int(os.getenv("RABBITMQ_PORT", "5672") or 5672)
    ok_rabbit, rabbit_ms, rabbit_err = _check_tcp(rabbit_host, rabbit_port)
    if ok_rabbit:
        integrations.append({
            "name": "RabbitMQ (Filas de Disparo e Eventos)",
            "status": "ok",
            "detail": f"Broker AMQP respondendo em {rabbit_ms} ms ({rabbit_host}:{rabbit_port}).",
        })
    else:
        integrations.append({
            "name": "RabbitMQ (Filas de Disparo e Eventos)",
            "status": "warning",
            "detail": f"Indisponível em {rabbit_host}:{rabbit_port}.",
        })
        issues.append({
            "severity": "warning",
            "category": "Integração",
            "section": "RabbitMQ (Filas de Disparo e Eventos)",
            "message": f"Não foi possível conectar ao RabbitMQ em {rabbit_host}:{rabbit_port} ({rabbit_err[:120]}).",
            "recommendation": "Verifique se o serviço RabbitMQ está rodando e se RABBITMQ_HOST está correto.",
        })

    # 3. Storage S3 / MinIO
    s3_bucket = (os.getenv("S3_BUCKET_NAME") or "").strip()
    s3_endpoint = (os.getenv("S3_ENDPOINT_URL") or "").strip()
    if s3_bucket or s3_endpoint:
        integrations.append({
            "name": "Storage S3 / MinIO (Mídias e Backups)",
            "status": "ok",
            "detail": f"Configurado para o bucket '{s3_bucket or 'padrão'}'.",
        })
    else:
        integrations.append({
            "name": "Storage S3 / MinIO (Mídias e Backups)",
            "status": "warning",
            "detail": "Variáveis S3/MinIO não configuradas (usando fallback local).",
        })
        issues.append({
            "severity": "warning",
            "category": "Integração",
            "section": "Storage S3 / MinIO (Mídias e Backups)",
            "message": "Storage S3/MinIO sem bucket configurado no ambiente.",
            "recommendation": "Configure S3_ENDPOINT_URL e S3_BUCKET_NAME no .env para persistência externa.",
        })

    # 4. E-mail Marketing / Transacional (Brevo / SMTP)
    has_brevo_env = bool((os.getenv("BREVO_API_KEY") or "").strip())
    has_email_cfg = db.query(models.EmailConfig.id).first() is not None
    if has_brevo_env or has_email_cfg:
        integrations.append({
            "name": "E-mail Transacional / Marketing (Brevo/SMTP)",
            "status": "ok",
            "detail": "Provedor de e-mail configurado no sistema.",
        })
    else:
        integrations.append({
            "name": "E-mail Transacional / Marketing (Brevo/SMTP)",
            "status": "warning",
            "detail": "Nenhum provedor de e-mail configurado.",
        })
        issues.append({
            "severity": "warning",
            "category": "Integração",
            "section": "E-mail Transacional / Marketing",
            "message": "Nenhuma chave BREVO_API_KEY ou configuração de e-mail encontrada.",
            "recommendation": "Configure o provedor em E-mail Marketing > Provedores ou defina BREVO_API_KEY.",
        })

    # 5. Meta Cloud API (WhatsApp)
    has_meta_cfg = (
        db.query(models.AppConfig.id)
        .filter(models.AppConfig.key.in_(["WA_ACCESS_TOKEN", "WA_PHONE_NUMBER_ID", "META_ACCESS_TOKEN"]))
        .first()
        is not None
    )
    if has_meta_cfg:
        integrations.append({
            "name": "Meta Cloud API (WhatsApp Oficial)",
            "status": "ok",
            "detail": "Credenciais de WhatsApp configuradas no banco.",
        })
    else:
        integrations.append({
            "name": "Meta Cloud API (WhatsApp Oficial)",
            "status": "warning",
            "detail": "Nenhum número oficial da Meta configurado ainda.",
        })
        issues.append({
            "severity": "warning",
            "category": "Integração",
            "section": "Meta Cloud API (WhatsApp Oficial)",
            "message": "Nenhuma configuração de credenciais Meta encontrada em AppConfig.",
            "recommendation": "Acesse Configurações do cliente para conectar a API Oficial do WhatsApp.",
        })

    # 6. Alertas de Infraestrutura (Webhook)
    infra_cfg = db.query(models.InfrastructureAlertConfig).first()
    has_infra_webhook = bool(infra_cfg and (infra_cfg.webhook_url or "").strip())
    if has_infra_webhook:
        integrations.append({
            "name": "Alertas de Infraestrutura (Webhook)",
            "status": "ok",
            "detail": "Webhook de alertas de RAM, CPU e Banco configurado.",
        })
    else:
        integrations.append({
            "name": "Alertas de Infraestrutura (Webhook)",
            "status": "warning",
            "detail": "Nenhum Webhook de alertas de infraestrutura configurado.",
        })
        issues.append({
            "severity": "warning",
            "category": "Integração",
            "section": "Alertas de Infraestrutura (Webhook)",
            "message": "Nenhuma URL de webhook configurada para alertas de RAM, CPU e Banco.",
            "recommendation": "Acesse Servidor e Logs > Infraestrutura > Configurações de Alertas e informe uma URL.",
        })

    # 7. Disparos & Filas (últimas 24h)
    since_24h = datetime.now(timezone.utc) - timedelta(hours=24)
    failed_24h = int(
        db.query(func.count(models.ScheduledTrigger.id))
        .filter(
            models.ScheduledTrigger.status == "failed",
            models.ScheduledTrigger.created_at >= since_24h,
        )
        .scalar()
        or 0
    )
    if failed_24h == 0:
        integrations.append({
            "name": "Disparos & Filas (24h)",
            "status": "ok",
            "detail": "Nenhuma falha de disparo registrada nas últimas 24 horas.",
        })
    else:
        integrations.append({
            "name": "Disparos & Filas (24h)",
            "status": "warning",
            "detail": f"{failed_24h} disparo(s) com falha nas últimas 24 horas.",
        })
        issues.append({
            "severity": "warning",
            "category": "Filas",
            "section": "Disparos & Filas (24h)",
            "message": f"Foram registrados {failed_24h} disparo(s) com status 'failed' nas últimas 24 horas.",
            "recommendation": "Verifique o Histórico de Disparos e o Servidor de Logs para detalhes dos erros.",
        })

    return integrations


def serialize_audit(audit: models.SystemHealthAudit) -> Dict[str, Any]:
    created_iso = None
    if audit.created_at:
        dt = audit.created_at
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        created_iso = dt.isoformat()

    return {
        "id": audit.id,
        "trigger_type": audit.trigger_type or "manual",
        "status": audit.status or "ok",
        "triggered_by_user_id": audit.triggered_by_user_id,
        "duration_ms": int(audit.duration_ms or 0),
        "error_count": int(audit.error_count or 0),
        "warning_count": int(audit.warning_count or 0),
        "avg_db_query_ms": float(audit.avg_db_query_ms or 0.0),
        "max_db_query_ms": float(audit.max_db_query_ms or 0.0),
        "total_sql_queries": int(audit.total_sql_queries or 0),
        "issues": audit.issues_json or [],
        "perf_metrics": audit.perf_metrics_json or {},
        "created_at": created_iso,
    }


def run_platform_audit(
    db: Session,
    triggered_by_user_id: Optional[int],
    trigger_type: str = "manual",
) -> Dict[str, Any]:
    started = time.perf_counter()
    issues: List[Dict[str, Any]] = []

    logger.info(f"🛡️ [SYSTEM_AUDIT] Iniciando auditoria completa (user_id={triggered_by_user_id})")
    sql_metrics = _run_sql_profiler(db, issues)
    integrations = _run_integration_checks(db, issues)

    duration_ms = int(round((time.perf_counter() - started) * 1000.0))
    error_count = sum(1 for i in issues if i.get("severity") == "error")
    warning_count = sum(1 for i in issues if i.get("severity") == "warning")
    status = _compute_status(error_count, warning_count)

    perf_metrics = {
        "sql_modules": sql_metrics["modules"],
        "integrations": integrations,
        "checklist": [
            {"name": "Profiler de Consultas SQL", "status": "ok"},
            {"name": "Saúde das Integrações", "status": status},
        ],
        "ui_audit": None,
    }

    audit = models.SystemHealthAudit(
        trigger_type=trigger_type,
        status=status,
        triggered_by_user_id=triggered_by_user_id,
        duration_ms=duration_ms,
        error_count=error_count,
        warning_count=warning_count,
        avg_db_query_ms=sql_metrics["avg_db_query_ms"],
        max_db_query_ms=sql_metrics["max_db_query_ms"],
        total_sql_queries=sql_metrics["total_sql_queries"],
        issues_json=issues,
        perf_metrics_json=perf_metrics,
    )
    db.add(audit)
    db.commit()
    db.refresh(audit)

    logger.info(
        f"✅ [SYSTEM_AUDIT] Auditoria #{audit.id} concluída (status={status}, erros={error_count}, avisos={warning_count}, {duration_ms}ms)"
    )
    return serialize_audit(audit)


def attach_ui_audit_report(
    db: Session,
    audit: models.SystemHealthAudit,
    payload: UiAuditReportPayload,
) -> Dict[str, Any]:
    perf = dict(audit.perf_metrics_json or {})
    issues = [i for i in (audit.issues_json or []) if i.get("category") != "Interface (UI)"]

    ui_dict = payload.model_dump()
    perf["ui_audit"] = ui_dict

    ui_error_count = 0
    for screen in payload.screens:
        if screen.status == "error" or screen.errors:
            for err in screen.errors:
                ui_error_count += 1
                issues.append({
                    "severity": "error",
                    "category": "Interface (UI)",
                    "section": screen.label,
                    "entity_id": screen.entity_id,
                    "entity_title": screen.entity_title,
                    "message": err.message,
                    "recommendation": (
                        f"Verifique o endpoint {err.url} (HTTP {err.status_code}) e o console da tela '{screen.label}'."
                        if err.url
                        else f"Inspecione o console do navegador na tela '{screen.label}' para corrigir a falha."
                    ),
                })

    checklist = [c for c in perf.get("checklist", []) if c.get("name") != "Varredura de Telas & Botões (UI)"]
    checklist.append({
        "name": "Varredura de Telas & Botões (UI)",
        "status": "critical" if ui_error_count > 0 else "ok",
    })
    perf["checklist"] = checklist

    audit.perf_metrics_json = perf
    audit.issues_json = issues
    flag_modified(audit, "perf_metrics_json")
    flag_modified(audit, "issues_json")

    audit.error_count = sum(1 for i in issues if i.get("severity") == "error")
    audit.warning_count = sum(1 for i in issues if i.get("severity") == "warning")
    audit.status = _compute_status(audit.error_count, audit.warning_count)
    audit.duration_ms = int(audit.duration_ms or 0) + int(payload.duration_ms or 0)

    db.commit()
    db.refresh(audit)
    logger.info(
        f"🖥️ [SYSTEM_AUDIT] Relatório UI anexado na auditoria #{audit.id} ({payload.total_screens} telas, {payload.total_buttons_tested} botões, erros_ui={ui_error_count})"
    )
    return serialize_audit(audit)
