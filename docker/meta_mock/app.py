"""Mock Server local da Meta WhatsApp Cloud API para testes de escala sem custo."""
import asyncio
import os
import time
import uuid

from fastapi import FastAPI, Request
import httpx

app = FastAPI(title="Meta WhatsApp Cloud API Mock")

WEBHOOK_TARGET_URL = os.getenv("WEBHOOK_TARGET_URL", "http://zapvoice_app:8000/api/meta")


async def _send_webhook_lifecycle(phone_id: str, to_phone: str, wamid: str) -> None:
    """Envia webhooks simulados de sent -> delivered -> read para o ZapVoice."""
    steps = [
        ("sent", 0.1),
        ("delivered", 0.3),
        ("read", 0.6),
    ]
    async with httpx.AsyncClient(timeout=10.0) as client:
        for status_name, delay in steps:
            await asyncio.sleep(delay)
            payload = {
                "object": "whatsapp_business_account",
                "entry": [
                    {
                        "id": "mock_waba_id",
                        "changes": [
                            {
                                "field": "messages",
                                "value": {
                                    "messaging_product": "whatsapp",
                                    "metadata": {
                                        "display_phone_number": "5511999999999",
                                        "phone_number_id": phone_id,
                                    },
                                    "statuses": [
                                        {
                                            "id": wamid,
                                            "status": status_name,
                                            "timestamp": str(int(time.time())),
                                            "recipient_id": to_phone,
                                        }
                                    ],
                                },
                            }
                        ],
                    }
                ],
            }
            try:
                await client.post(WEBHOOK_TARGET_URL, json=payload)
            except Exception:
                pass


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/{version}/{phone_id}/messages")
async def send_message(version: str, phone_id: str, request: Request):
    body = await request.json()
    to_phone = str(body.get("to") or "5511999999999")
    wamid = f"wamid.MOCK_{uuid.uuid4().hex[:16]}"
    asyncio.create_task(_send_webhook_lifecycle(phone_id, to_phone, wamid))
    return {
        "messaging_product": "whatsapp",
        "contacts": [{"input": to_phone, "wa_id": to_phone}],
        "messages": [{"id": wamid}],
    }


@app.post("/{version}/{phone_id}/media")
async def upload_media(version: str, phone_id: str):
    return {"id": f"mock_media_{uuid.uuid4().hex[:12]}"}
