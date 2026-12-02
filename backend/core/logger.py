import logging
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from logging.handlers import TimedRotatingFileHandler

# Pasta dedicada para logs — mapeada para um volume Docker persistente
# (/app/logs) para não perder o histórico quando os containers reiniciam.
LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs")
try:
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR, exist_ok=True)
except Exception:
    pass
LOG_FILE_PATH = os.path.join(LOG_DIR, "zapvoice_debug.log")





def br_time_converter(*args):
    """Converte o timestamp para o fuso horário de Brasília (GMT-3)"""
    # args[1] se fornecido é o timestamp, se não usamos time.time()
    ts = args[1] if len(args) > 1 else time.time()
    utc_dt = datetime.fromtimestamp(ts, timezone.utc)
    br_dt = utc_dt.astimezone(timezone(timedelta(hours=-3)))
    return br_dt.timetuple()

# Aplica o conversor globalmente para o logging
logging.Formatter.converter = br_time_converter

SENSITIVE_QUERY_PATTERN = re.compile(
    r'((?:token|access_token|api_key)=)[^&\s"\']+',
    re.IGNORECASE,
)


def mask_sensitive_log_text(text: str) -> str:
    """Mascara valores sensíveis (tokens/chaves em query strings) nos logs."""
    return SENSITIVE_QUERY_PATTERN.sub(r"\1****", text)


class PlainBrFormatter(logging.Formatter):
    """Formatter padrão sem cores com horário de Brasília e máscara de segredos."""

    def __init__(self):
        super().__init__(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            datefmt="%d/%m/%y %H:%M:%S",
        )

    def format(self, record):
        return mask_sensitive_log_text(super().format(record))


# Configuração de cores para terminal (opcional)
class ColoredFormatter(logging.Formatter):
    """Formatter com cores para melhor visualização no terminal"""
    
    grey = "\x1b[38;21m"
    blue = "\x1b[38;5;39m"
    yellow = "\x1b[38;5;226m"
    red = "\x1b[38;5;196m"
    bold_red = "\x1b[31;1m"
    reset = "\x1b[0m"

    FORMATS = {
        logging.DEBUG: grey + "%(asctime)s - %(name)s - %(levelname)s - %(message)s" + reset,
        logging.INFO: blue + "%(asctime)s - %(name)s - %(levelname)s - %(message)s" + reset,
        logging.WARNING: yellow + "%(asctime)s - %(name)s - %(levelname)s - %(message)s" + reset,
        logging.ERROR: red + "%(asctime)s - %(name)s - %(levelname)s - %(message)s" + reset,
        logging.CRITICAL: bold_red + "%(asctime)s - %(name)s - %(levelname)s - %(message)s" + reset
    }

    def format(self, record):
        log_fmt = self.FORMATS.get(record.levelno, self.FORMATS[logging.INFO])
        formatter = logging.Formatter(log_fmt, datefmt='%d/%m/%y %H:%M:%S')
        return mask_sensitive_log_text(formatter.format(record))


def setup_logger(name: str = "zapvoice", level: str = "INFO") -> logging.Logger:
    """
    Configura e retorna um logger estruturado.
    
    Args:
        name: Nome do logger (geralmente __name__ do módulo)
        level: Nível de log (DEBUG, INFO, WARNING, ERROR, CRITICAL)
    
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(name)
    
    # Evita duplicação de handlers
    if logger.handlers:
        return logger
    
    # Converte string para nível
    log_level = getattr(logging, level.upper(), logging.INFO)
    logger.setLevel(log_level)
    logger.propagate = False # Evita duplicar logs se o root logger tiver handlers
    
    # Handler para console
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    console_handler.setFormatter(ColoredFormatter())
    logger.addHandler(console_handler)
    
    # Handler para arquivo com rotação diária
    try:
        file_handler = TimedRotatingFileHandler(
            LOG_FILE_PATH,
            when="midnight",       # Rotaciona todo dia à meia-noite
            interval=1,
            backupCount=7,         # Mantém apenas os últimos 7 arquivos (7 dias)
            encoding="utf-8",
            atTime=None,
        )
        file_handler.setLevel(log_level)
        file_handler.setFormatter(PlainBrFormatter())
        logger.addHandler(file_handler)
    except Exception as err:
        pass

    
    return logger


def configure_uvicorn_logging() -> None:
    """Aplica o formato padrão (data/hora de Brasília e máscara) aos loggers do Uvicorn."""
    logging.Formatter.converter = br_time_converter
    for uvicorn_logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        uv_logger = logging.getLogger(uvicorn_logger_name)
        for handler in uv_logger.handlers:
            handler.setFormatter(ColoredFormatter())


# Logger padrão da aplicação
logger = setup_logger("zapvoice", "INFO")
configure_uvicorn_logging()
