import importlib.util
from pathlib import Path

from fastapi import Depends, FastAPI

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_script(script_name: str):
    path = ROOT / "scripts" / script_name
    spec = importlib.util.spec_from_file_location(script_name.replace(".py", ""), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_audit_endpoints_detecta_dependencia_de_autenticacao():
    mod = _load_script("audit_endpoints.py")

    def get_current_user():
        return {"id": 1}

    test_app = FastAPI()

    @test_app.get("/api/privada-protegida")
    def rota_protegida(user=Depends(get_current_user)):
        return user

    @test_app.get("/api/privada-sem-auth")
    def rota_aberta():
        return {"ok": True}

    rotas = {r.path: r for r in test_app.routes if hasattr(r, "dependant")}
    deps_ok = mod._collect_dependency_names(rotas["/api/privada-protegida"].dependant)
    deps_fail = mod._collect_dependency_names(rotas["/api/privada-sem-auth"].dependant)

    assert "get_current_user" in deps_ok
    assert not any(
        any(kw in dep.lower() for kw in mod.AUTH_DEPENDENCY_KEYWORDS)
        for dep in deps_fail
    )


def test_release_check_python_syntax_passa_no_backend():
    mod = _load_script("release.py")
    assert mod.check_python_syntax() == 0
