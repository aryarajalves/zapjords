#!/usr/bin/env python3
"""
scripts/audit_endpoints.py
Auditoria automatizada dos endpoints da API FastAPI:
1. Carrega todas as rotas registradas na aplicação.
2. Mapeia métodos HTTP, paths e dependências reais de autenticação/autorização.
3. Bloqueia qualquer rota interna nova sem dependência de segurança (get_current_user / admin / client / api_key).
4. Gera relatório de cobertura de documentação (summary / docstring).
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"

# Configuração de variáveis mínimas para inspeção
if not os.getenv("DATABASE_URL"):
    os.environ["DATABASE_URL"] = "sqlite:///:memory:"
if not os.getenv("SECRET_KEY"):
    os.environ["SECRET_KEY"] = "audit_endpoints_jwt_secret_key_32_chars_min"
os.environ["TESTING"] = "true"

sys.path.insert(0, str(BACKEND_DIR))

# Rotas intencionalmente públicas, webhooks externos ou infraestrutura/SPA
PUBLIC_PREFIXES = (
    "/api/meta",
    "/api/old-catch",
    "/api/auth/login",
    "/api/auth/register",
    "/api/auth/forgot-password",
    "/api/auth/reset-password",
    "/api/auth/verify",
    "/api/auth/invitations/",
    "/api/webhooks/catch",
    "/api/webhooks/public/",
    "/api/webhooks/{integration_uuid}",
    "/api/waba/webhook",
    "/api/whatsapp/status",
    "/api/instagram/webhook",
    "/api/email/inbound-webhook",
    "/api/email/status-webhook",
    "/api/email/track/",
    "/api/email-marketing/track/",
    "/api/email/unsubscribe",
    "/api/p/",
    "/api/checkout-presell/public/",
    "/api/media/proxy/",
    "/api/chat/media/",
    "/api/settings/branding",
    "/api/ai/models",
    "/api/ping",
    "/api/upload-probe",
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/static",
    "/env-config.js",
)

PUBLIC_EXACT_PATHS = {"/", "/{full_path:path}"}

# Rotas legadas conhecidas sem Depends de auth explícito (avisadas no relatório para revisão futura)
LEGACY_EXEMPT_PATHS = {
    "/api/events/bulk-delete",
    "/api/events/{event_id}",
    "/api/events/{event_id}/retry",
    "/api/{webhook_id}/events",
    "/api/{webhook_id}/recalculate",
}

AUTH_DEPENDENCY_KEYWORDS = ("user", "admin", "auth", "api_key", "token", "client")


def _collect_dependency_names(dependant) -> set:
    names = set()
    if dependant is None:
        return names
    call = getattr(dependant, "call", None)
    if call is not None:
        names.add(getattr(call, "__name__", str(call)))
    for sub in getattr(dependant, "dependencies", None) or []:
        names |= _collect_dependency_names(sub)
    return names


def audit_endpoints():
    print("=" * 70)
    print("🛡️  [AUDIT ENDPOINTS] Auditando endpoints e segurança real da API FastAPI...")
    print("=" * 70)

    try:
        from main import app
    except Exception as e:
        print(f"\n❌ [ERRO] Falha ao carregar main.py: {e}")
        import traceback
        traceback.print_exc()
        return 1

    routes = [r for r in app.routes if hasattr(r, "methods")]
    print(f"\n📊 Total de endpoints registrados: {len(routes)}")

    methods_count = {}
    missing_summary = []
    public_routes = []
    protected_routes = []
    legacy_unprotected = []
    unprotected_violations = []

    for r in routes:
        methods = sorted(r.methods - {"HEAD", "OPTIONS"} if r.methods else [])
        for m in methods:
            methods_count[m] = methods_count.get(m, 0) + 1

        path = getattr(r, "path", "")
        summary = getattr(r, "summary", None) or getattr(r, "description", None)
        if not summary and not (getattr(r, "endpoint", None) and r.endpoint.__doc__):
            missing_summary.append(f"{methods} {path}")

        is_public = path in PUBLIC_EXACT_PATHS or any(path.startswith(prefix) for prefix in PUBLIC_PREFIXES)
        if is_public:
            public_routes.append(f"{methods} {path}")
            continue

        dep_names = _collect_dependency_names(getattr(r, "dependant", None))
        has_auth = any(
            any(kw in dep.lower() for kw in AUTH_DEPENDENCY_KEYWORDS)
            for dep in dep_names
        )

        if has_auth:
            protected_routes.append(f"{methods} {path}")
        elif path in LEGACY_EXEMPT_PATHS:
            legacy_unprotected.append(f"{methods} {path}")
        else:
            unprotected_violations.append(f"{methods} {path}")

    print("\n📈 Distribuição por Método HTTP:")
    for m, count in sorted(methods_count.items()):
        print(f"   • {m:<7}: {count} rotas")

    print(f"\n🔒 Endpoints Protegidos (Depends verificado): {len(protected_routes)}")
    print(f"🌐 Endpoints Públicos / Webhooks / SPA:       {len(public_routes)}")

    if legacy_unprotected:
        print(f"\n⚠️  Rotas legadas sem Depends de autenticação ({len(legacy_unprotected)}) — revisão recomendada:")
        for route in legacy_unprotected:
            print(f"   - {route}")

    if missing_summary:
        print(f"\nℹ️  {len(missing_summary)} endpoints sem summary/docstring explícito (documentação opcional).")

    if unprotected_violations:
        print(f"\n❌ [BLOQUEADO] {len(unprotected_violations)} rota(s) interna(s) SEM dependência de autenticação:")
        for v in unprotected_violations:
            print(f"   🚫 {v}")
        print("\nAdicione Depends(get_current_user) / get_validated_client_id ou inclua em PUBLIC_PREFIXES se for intencionalmente pública.")
        print("=" * 70)
        return 1

    print("\n✅ [SUCESSO] Auditoria real de segurança e rotas concluída com êxito!")
    print("=" * 70)
    return 0


if __name__ == "__main__":
    sys.exit(audit_endpoints())
