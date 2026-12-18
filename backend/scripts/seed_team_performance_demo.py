"""
Script para popular (ou limpar) dados realistas de demonstração no painel
Desempenho da Equipe (IA + humanos + super_admin) para o cliente informado.

Uso:
    python scripts/seed_team_performance_demo.py --client-id 14
    python scripts/seed_team_performance_demo.py --client-id 14 --clean
"""
import argparse
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from database import SessionLocal
from models.auth import User
from models.chat import ChatConversation, ChatMessage
from models.client import Client
from services.team_performance_service import set_ai_label

DEMO_PHONE_PREFIX = "55009999"
DEMO_AI_LABEL = "agente_ia"


def clean_demo_data(db, client_id: int) -> int:
    convos = (
        db.query(ChatConversation)
        .filter(
            ChatConversation.client_id == client_id,
            ChatConversation.phone.like(f"{DEMO_PHONE_PREFIX}%"),
        )
        .all()
    )
    count = len(convos)
    for c in convos:
        db.query(ChatMessage).filter(ChatMessage.conversation_id == c.id).delete()
        db.delete(c)
    db.commit()
    print(f"Limpeza concluída: {count} conversa(s) demo removida(s) do cliente {client_id}.")
    return count


def seed_demo_data(db, client_id: int) -> None:
    client = db.query(Client).filter(Client.id == client_id).first()
    if not client:
        print(f"Cliente {client_id} não encontrado.")
        return

    clean_demo_data(db, client_id)

    # Buscar super_admin e demais usuários do cliente
    users = (
        db.query(User)
        .filter(
            (User.client_id == client_id)
            | (User.accessible_clients.any(Client.id == client_id))
        )
        .all()
    )
    super_admin = next((u for u in users if u.role == "super_admin"), None)
    others = [u for u in users if not super_admin or u.id != super_admin.id]
    seller_a = others[0] if len(others) > 0 else super_admin
    seller_b = others[1] if len(others) > 1 else seller_a

    if not super_admin and not seller_a:
        print("Nenhum usuário encontrado para vincular às conversas demo.")
        return

    # Configurar etiqueta de IA para o cliente
    set_ai_label(db, client_id, DEMO_AI_LABEL)

    now = datetime.now(timezone.utc)
    # Garantir que as mensagens caiam dentro do dia de hoje (Brasília UTC-3)
    base = now - timedelta(hours=2)

    scenarios = [
        # (phone_suffix, name, labels, exchanges: [(sender_type, user_obj, offset_sec, text)])
        (
            "0001",
            "Marina Souza (Demo IA)",
            [DEMO_AI_LABEL, "lead_bussola"],
            [
                ("contact", None, 0, "Oi, como funciona o acesso ao curso?"),
                ("agent", None, 6, "Olá, Marina! Seu acesso é liberado na hora pela Área de Membros."),
                ("contact", None, 120, "E qual é o link para entrar?"),
                ("agent", None, 134, "Você pode acessar direto pelo link enviado no seu e-mail!"),
            ],
        ),
        (
            "0002",
            "Lucas Oliveira (Demo IA)",
            [DEMO_AI_LABEL, "comunidade_nova"],
            [
                ("contact", None, 60, "Não recebi meu login ainda."),
                ("agent", None, 72, "Pode me confirmar o e-mail usado na compra?"),
                ("contact", None, 200, "lucas@exemplo.com"),
                ("user", super_admin, 218, "Encontrei aqui! Reenviei o acesso para o seu e-mail."),
            ],
        ),
        (
            "0003",
            "Fernanda Lima (Demo IA)",
            [DEMO_AI_LABEL],
            [
                ("contact", None, 300, "Tem suporte aos fins de semana?"),
                ("agent", None, 309, "Sim! Nosso Agente de IA atende 24h e a equipe humana responde em horário comercial."),
            ],
        ),
        (
            "0004",
            "Rafael Mendes (Demo Super Admin)",
            ["suporte"],
            [
                ("contact", None, 0, "Quero fechar o plano anual, tem desconto?"),
                ("user", super_admin, 185, "Fala Rafael! Consigo uma condição especial hoje no anual."),
                ("contact", None, 600, "Perfeito, me manda o link!"),
                ("user", super_admin, 695, "Segue o link exclusivo para finalizar com desconto."),
            ],
        ),
        (
            "0005",
            "Juliana Costa (Demo Vendedor)",
            ["comunidade"],
            [
                ("contact", None, 100, "Consigo parcelar no cartão?"),
                ("user", seller_a, 520, "Oi Juliana! Sim, em até 12x no cartão."),
                ("contact", None, 900, "Ótimo, vou confirmar ainda hoje."),
                ("user", seller_a, 1040, "Fico à disposição se precisar de ajuda!"),
            ],
        ),
        (
            "0006",
            "Pedro Alves (Demo Janela Longa)",
            ["lead_bussola"],
            [
                ("contact", None, -6 * 3600, "Mandei mensagem ontem à noite, ainda dá tempo?"),
                ("user", seller_b, 1200, "Bom dia, Pedro! Dá tempo sim, vou te explicar tudo agora."),
            ],
        ),
    ]

    created_msgs = 0
    for suffix, name, labels, exchanges in scenarios:
        convo = ChatConversation(
            client_id=client_id,
            phone=f"{DEMO_PHONE_PREFIX}{suffix}",
            contact_name=name,
            status="open",
            unread_count=0,
            labels=labels,
            last_message_at=base + timedelta(seconds=exchanges[-1][2]),
        )
        db.add(convo)
        db.flush()

        for idx, (s_type, user_obj, offset_sec, text) in enumerate(exchanges):
            ts = base + timedelta(seconds=offset_sec)
            msg = ChatMessage(
                conversation_id=convo.id,
                wa_message_id=f"demo_tp_{client_id}_{suffix}_{idx}",
                sender_type=s_type,
                user_id=user_obj.id if user_obj else None,
                content=text,
                message_type="text",
                status="read",
                timestamp=ts,
            )
            db.add(msg)
            created_msgs += 1

    db.commit()
    print(
        f"✅ Dados demo criados para '{client.name}' (ID {client_id}): "
        f"{len(scenarios)} conversas, {created_msgs} mensagens | Etiqueta IA: '{DEMO_AI_LABEL}'."
    )


def main():
    parser = argparse.ArgumentParser(description="Popular ou limpar dados demo de Desempenho da Equipe")
    parser.add_argument("--client-id", type=int, default=14, help="ID do cliente (padrão: 14)")
    parser.add_argument("--clean", action="store_true", help="Remove apenas os dados demo deste cliente")
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.clean:
            clean_demo_data(db, args.client_id)
        else:
            seed_demo_data(db, args.client_id)


if __name__ == "__main__":
    main()
