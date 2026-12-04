import os                          # Lê variáveis de ambiente do sistema (.env)
import hmac                        # Autenticação e cálculo de Pimenta (Pepper) via HMAC
import hashlib                     # Gera hash SHA256 — usado no HMAC e como fallback legado
from contextvars import ContextVar  # Permite isolar o contexto da requisição por thread/task
from fastapi import Request        # Representação da requisição HTTP
from slowapi import Limiter        # Limitador de requisições — bloqueia abuso de endpoints
from core.logger import setup_logger                # Logger interno do projeto
from slowapi.util import get_remote_address         # Pega o IP de quem fez a requisição
from passlib.context import CryptContext            # Gerenciador de algoritmos de hash de senha
from datetime import datetime, timedelta, timezone  # Manipulação de datas e fusos horários
from typing import Optional                         # Permite parâmetros opcionais nas funções
from jose import jwt, JWTError     # Geração e validação de tokens JWT

logger = setup_logger("security")

# Contexto global para armazenar a requisição atual de forma thread-safe
request_var: ContextVar[Request] = ContextVar("request_var")

class RequestContextMiddleware:
    """
    Middleware ASGI que captura a requisição atual do ciclo HTTP e a armazena
    em uma variável de contexto isolada, permitindo acesso dinâmico posterior.
    """
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive=receive)
        token = request_var.set(request)
        try:
            await self.app(scope, receive, send)
        finally:
            request_var.reset(token)

# ── Rate Limiter ──────────────────────────────────────────────────────────────
# Lê do .env se o rate limit está habilitado (padrão: true)
# Desativa automaticamente durante testes (TESTING=true) para não interferir
RATE_LIMIT_ENABLED = os.getenv("RATE_LIMIT_ENABLED", "true").lower() == "true" and os.getenv("TESTING") != "true"

# Valores de limite definidos diretamente no código
RATE_LIMIT_READ = "1000/minute"
RATE_LIMIT_WRITE = "300/minute"

def get_rate_limit_key(request: Request) -> str:
    """
    Identifica cada requisição pelo ID do usuário autenticado (extraído do JWT),
    em vez de usar o IP da requisição.
    
    Isso é necessário porque em produção todos os clientes chegam através do mesmo
    proxy reverso e compartilhariam o mesmo IP, derrubando o rate limit para todos
    ao mesmo tempo.
    
    Fallback: se o token não existir ou for inválido, usa o IP como chave
    (cobre endpoints públicos como /health e /login).
    """
    try:
        # Tentar extrair do Authorization Header (Bearer token)
        auth_header = request.headers.get("Authorization", "")
        token = None
        if auth_header.startswith("Bearer "):
            token = auth_header.split(" ")[1]
        
        # Tentar extrair do X-API-Key Header (API Keys externas)
        if not token:
            token = request.headers.get("X-API-Key", "")

        # API Keys (zv_live_...) não são JWT: a chave do limite é o hash da própria key,
        # assim cada integração tem seu limite isolado (e não cai no IP compartilhado do proxy).
        if token and token.startswith("zv_live_"):
            return f"apikey:{hashlib.sha256(token.encode('utf-8')).hexdigest()[:32]}"

        if token:
            _secret = os.getenv("SECRET_KEY", "").strip('"').strip("'").strip()
            payload = jwt.decode(token, _secret, algorithms=["HS256"])
            user_email = payload.get("sub")
            if user_email:
                # Chave = email do usuário — único por sessão autenticada
                return f"user:{user_email}"
    except (JWTError, Exception):
        pass
    
    # Fallback para IP — cobre rotas não autenticadas
    return get_remote_address(request)

def get_dynamic_rate_limit() -> str:
    """
    Retorna dinamicamente o rate limit correspondente ao método HTTP da requisição.
    Se for GET (visualização), retorna o limite de leitura.
    Se for POST, PUT, DELETE, PATCH, etc., retorna o limite de escrita.
    """
    try:
        request = request_var.get()
        if request.method == "GET":
            return RATE_LIMIT_READ
        return RATE_LIMIT_WRITE
    except Exception:
        # Fallback se executado fora de um contexto de requisição
        return RATE_LIMIT_READ

limiter = Limiter(
    key_func=get_rate_limit_key,              # Identifica por usuário (JWT) em vez de IP
    default_limits=[get_dynamic_rate_limit],  # Limite dinâmico baseado no método HTTP
    enabled=RATE_LIMIT_ENABLED                # Liga/desliga conforme a variável de ambiente
)

# ── Configuração da Autenticação ──────────────────────────────────────────────
# Lê a SECRET_KEY do .env e remove aspas extras que o Portainer/Docker pode injetar
SECRET_KEY = os.getenv("SECRET_KEY", "").strip('"').strip("'").strip()

if not SECRET_KEY:
    # SECRET_KEY ausente — erro crítico, impede o servidor de subir
    logger.error("❌ SECRET_KEY não configurada no .env — o servidor não pode iniciar sem ela!")
    raise ValueError("SECRET_KEY não configurada. Adicione SECRET_KEY no .env para continuar.")
elif len(SECRET_KEY) < 32:
    # Chaves muito curtas são inseguras — lança erro e impede o servidor de subir
    raise ValueError(
        "SECRET_KEY deve ter no mínimo 32 caracteres. "
        "Gere uma chave segura com: python -c \"import secrets; print(secrets.token_urlsafe(64))\""
    )

ALGORITHM = "HS256"               # Algoritmo de assinatura do JWT (HMAC + SHA-256)
ACCESS_TOKEN_EXPIRE_MINUTES = 10080  # Token expira em 7 dias (168 horas / 10080 minutos)

# Pimenta (Pepper) secreta lida do ambiente para blindagem contra dumps de banco
PASSWORD_PEPPER = os.getenv("PASSWORD_PEPPER", "")

# Configura o Argon2id como algoritmo primário de hash de senhas (Memory-Hard)
# com fallback automático para bcrypt se o backend CFFI do Argon2 não estiver disponível no ambiente.
try:
    pwd_context = CryptContext(
        schemes=["argon2", "bcrypt"],
        deprecated="auto",
        argon2__memory_cost=65536,
        argon2__time_cost=3,
        argon2__parallelism=2,
    )
    # Testa se o backend funciona sem erro
    pwd_context.hash("probe_argon2")
except Exception:
    logger.warning("⚠️ Backend Argon2 não disponível no ambiente atual. Utilizando Bcrypt como fallback seguro.")
    pwd_context = CryptContext(
        schemes=["bcrypt"],
        deprecated="auto"
    )



def _apply_pepper(password: str) -> str:
    """
    Aplica a Pimenta (Pepper) secreta à senha via HMAC-SHA256.
    Garante tamanho fixo de 64 chars e impede quebra por força bruta offline sem o .env.
    """
    if not PASSWORD_PEPPER:
        return password
    return hmac.new(
        PASSWORD_PEPPER.encode("utf-8"),
        password.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verifica se a senha digitada bate com o hash salvo no banco.
    Suporta de forma transparente:
      1. Argon2id com Pimenta (padrão atual)
      2. Argon2id sem Pimenta (fallback)
      3. Bcrypt legado (com ou sem pimenta)
      4. SHA256 legado
    """
    if not hashed_password or not plain_password:
        return False

    # 1. Se for hash Argon2 ($argon2id / $argon2i / $argon2d)
    if hashed_password.startswith("$argon2"):
        try:
            # Tenta com pimenta primeiro
            if pwd_context.verify(_apply_pepper(plain_password), hashed_password):
                return True
        except Exception:
            pass
        try:
            # Fallback sem pimenta
            if pwd_context.verify(plain_password, hashed_password):
                return True
        except Exception:
            pass
        return False

    # 2. Se for hash Bcrypt legado ($2a$ / $2b$ / $2y$)
    if hashed_password.startswith("$2"):
        try:
            if pwd_context.verify(plain_password, hashed_password):
                return True
        except Exception:
            pass
        try:
            if pwd_context.verify(_apply_pepper(plain_password), hashed_password):
                return True
        except Exception:
            pass
        return False

    # 3. Fallback para SHA256 legado
    try:
        if hashlib.sha256(plain_password.encode()).hexdigest() == hashed_password:
            return True
        if hashlib.sha256(_apply_pepper(plain_password).encode()).hexdigest() == hashed_password:
            return True
    except Exception:
        pass

    return False


def get_password_hash(password: str) -> str:
    """
    Transforma a senha em texto puro em um hash Argon2id irreversível protegido por Pimenta (Pepper).
    Esse hash é o que fica salvo no banco — nunca a senha original.
    """
    return pwd_context.hash(_apply_pepper(password))


def needs_rehash(hashed_password: str) -> bool:
    """
    Indica se o hash precisa ser migrado/atualizado para Argon2id + Pepper.
    Retorna True para senhas antigas em bcrypt ou sha256.
    """
    if not hashed_password:
        return True
    if not hashed_password.startswith("$argon2"):
        return True
    try:
        return pwd_context.needs_update(hashed_password)
    except Exception:
        return True


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Gera um token JWT assinado com a SECRET_KEY.
    O token carrega os dados do usuário (ex: email, role) e uma data de expiração.
    Após expirar, o token é inválido e o usuário precisa fazer login novamente.
    """
    to_encode = data.copy()  # Copia os dados para não modificar o original

    # Define quando o token vai expirar
    # Se não passou um tempo personalizado, usa o padrão de 7 dias
    expire = datetime.now(timezone.utc) + (
        expires_delta if expires_delta else timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    to_encode.update({"exp": expire})  # Adiciona a data de expiração dentro do token

    # Assina e retorna o token JWT
    # jwt.encode transforma o dicionário em uma string criptografada
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)


def validate_password_strength(password: str) -> tuple[bool, str]:
    """
    Valida os requisitos rígidos de segurança da senha:
      - Mínimo de 12 caracteres e máximo de 128 caracteres.
      - Deve conter pelo menos uma letra minúscula.
      - Deve conter pelo menos uma letra maiúscula.
      - Deve conter pelo menos um número.
      - Deve conter pelo menos um caractere especial.
    Retorna (True, "") se válida ou (False, mensagem_erro) se inválida.
    """
    import re
    if not password or len(password) < 12:
        return False, "A senha deve ter no mínimo 12 caracteres."
    if len(password) > 128:
        return False, "A senha não pode ultrapassar 128 caracteres."
    if not re.search(r'[a-z]', password):
        return False, "A senha deve conter pelo menos uma letra minúscula (a-z)."
    if not re.search(r'[A-Z]', password):
        return False, "A senha deve conter pelo menos uma letra maiúscula (A-Z)."
    if not re.search(r'\d', password):
        return False, "A senha deve conter pelo menos um número (0-9)."
    if not re.search(r'[^A-Za-z0-9]', password):
        return False, "A senha deve conter pelo menos um caractere especial (ex: @, #, $, %, !)."
    return True, ""

