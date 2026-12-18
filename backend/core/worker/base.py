import asyncio
import logging
import os
from rabbitmq_client import rabbitmq
from core.logger import setup_logger

# Handlers
from .handlers.bulk import handle_bulk_send
from .handlers.funnel import handle_funnel_execution
from .handlers.whatsapp import handle_whatsapp_event
from .handlers.memory import handle_agent_memory_webhook

# Configuração de logs
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = setup_logger("Worker")

# Worker Configuration
EVENTS_PREFETCH_COUNT = int(os.getenv("RABBITMQ_EVENTS_PREFETCH_COUNT", 30))
BULK_PREFETCH_COUNT = int(os.getenv("RABBITMQ_BULK_PREFETCH_COUNT", 20))
MESSAGE_DELAY = float(os.getenv("RABBITMQ_MESSAGE_DELAY", 1.0))

async def start_worker():
    """Inicia o worker e conecta às filas"""
    logger.info(f"👷 Iniciando ZapVoice Worker Modular | Prefetch Bulk: {BULK_PREFETCH_COUNT} | Prefetch Eventos: {EVENTS_PREFETCH_COUNT} | Delay: {MESSAGE_DELAY}s")
    
    # Conecta ao RabbitMQ
    await rabbitmq.connect()
    
    # Define os consumidores
    logger.info("📡 Configurando consumidor: zapvoice_bulk_sends")
    await rabbitmq.consume("zapvoice_bulk_sends", handle_bulk_send, prefetch_count=BULK_PREFETCH_COUNT)
    
    logger.info("📡 Configurando consumidor: agent_memory_webhook_queue")
    await rabbitmq.consume("agent_memory_webhook_queue", handle_agent_memory_webhook, prefetch_count=1, requeue_on_error=True, max_retries=5)
    
    logger.info("📡 Configurando consumidor: whatsapp_events")
    await rabbitmq.consume("whatsapp_events", handle_whatsapp_event, prefetch_count=EVENTS_PREFETCH_COUNT)
    
    logger.info("📡 Configurando consumidor: zapvoice_funnel_executions")
    await rabbitmq.consume("zapvoice_funnel_executions", handle_funnel_execution, prefetch_count=5)
    
    logger.info("🚀 Worker rodando e aguardando processamento...")
    
    try:
        await asyncio.Future()
    except asyncio.CancelledError:
        logger.info("🛑 Worker parando...")
        await rabbitmq.close()
