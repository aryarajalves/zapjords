from services.webhooks_parsing.payload_parser import parse_webhook_payload


def test_parse_bussola_quiz_novo_formato_quiz_oferta():
    payload = {
        "evento": "quiz_oferta",
        "origem_disparo": "tempo_real",
        "webhook": "ZapJords — Resgate Oferta",
        "aid": "a1b2c3d4e5f6a1b2c3d4e5f6",
        "nome": "Maria Silva",
        "whatsapp": "+55 (11) 99999-0000",
        "whatsapp_digitos": "5511999990000",
        "sexo": "Mulher",
        "idade": 34,
        "data_nasc": "15/05/1992",
        "signo": "Touro",
        "hora_nasc": "14:30",
        "cidade_nasc": "São Paulo, SP",
        "assunto": "Dinheiro",
        "etapa_atual": "33. Viu a oferta",
        "progresso_pct": 94,
        "viu_oferta": True,
        "clicou_comprar": False,
        "comprou": False,
        "canal": "Anúncio · Instagram",
        "utm_source": "meta",
        "utm_medium": "CONJ_ABERTO",
        "utm_campaign": "BUS_VENDAS_QUIZ",
        "utm_content": "AD04_habito",
        "sck": "AD04_habito",
        "ab_teste": "a1b2c3d4e5f6",
        "ab_variante": "B",
        "chegou_em": "2027-01-01T10:15:00-03:00",
        "disparado_em": "2027-01-01T10:21:14-03:00",
    }

    parsed = parse_webhook_payload("bussola_quiz", payload)

    assert parsed["event_type"] == "quiz_oferta"
    assert parsed["raw_status"].lower() == "quiz — viu a oferta"
    assert parsed["name"] == "Maria Silva"
    assert parsed["first_name"] == "Maria"
    assert parsed["phone"] == "5511999990000"
    assert parsed["product_name"] == "Bússola Astrológica - Dinheiro"
    assert parsed["leitura_id"] == "a1b2c3d4e5f6a1b2c3d4e5f6"
    assert parsed["nascimento_data"] == "15/05/1992"
    assert parsed["nascimento_hora"] == "14:30"
    assert parsed["nascimento_completo"] == "15/05/1992 14:30"
    assert parsed["cidade"] == "São Paulo, SP"
    assert parsed["cidade_nome"] == "São Paulo"
    assert parsed["cidade_uf"] == "SP"
    assert parsed["quiz_area"] == "Dinheiro"
    assert parsed["signo"] == "Touro"
    assert parsed["sexo"] == "Mulher"
    assert parsed["idade"] == "34"
    assert parsed["viu_oferta"] is True
    assert parsed["clicou_comprar"] is False
    assert parsed["utm_source"] == "meta"
    assert parsed["utm_campaign"] == "BUS_VENDAS_QUIZ"
    assert parsed["sck"] == "AD04_habito"
    assert parsed["ab_variante"] == "B"
    assert parsed["variables"]["signo"] == "Touro"
    assert parsed["variables"]["viu_oferta"] == "Sim"
    assert parsed["variables"]["clicou_comprar"] == "Não"
    assert parsed["variables"]["utm_content"] == "AD04_habito"
    assert parsed["event_time"] == "2027-01-01T10:21:14-03:00"


def test_parse_bussola_quiz_mantem_compatibilidade_formato_legado():
    payload = {
        "tipo": "leitura_concluida",
        "nome_completo": "João Santos",
        "whatsapp": "(21) 98888-7777",
        "nascimento": {"dia": 5, "mes": 8, "ano": 1990, "hora": 9, "minuto": 15, "precisao": "exata"},
        "cidade": {"nome": "Rio de Janeiro", "uf": "RJ"},
        "quiz": {"area": "amor", "espelho": "E1", "quebra": "Q1"},
    }

    parsed = parse_webhook_payload("bussola_quiz", payload)

    assert parsed["event_type"] == "leitura_concluida"
    assert parsed["name"] == "João Santos"
    assert parsed["phone"] == "5521988887777"
    assert parsed["nascimento_completo"] == "05/08/1990 09:15"
    assert parsed["cidade"] == "Rio de Janeiro - RJ"
    assert parsed["quiz_area"] == "amor"
    assert parsed["product_name"] == "Bússola Astrológica - Amor"


def test_parse_bussola_quiz_usa_whatsapp_digitos_e_evento_dinamico():
    payload = {
        "evento": "quiz_abandonou",
        "nome": "Ana",
        "whatsapp_digitos": "5531977776666",
    }

    parsed = parse_webhook_payload("bussola_quiz", payload)

    assert parsed["event_type"] == "quiz_abandonou"
    assert parsed["phone"] == "5531977776666"
    assert parsed["name"] == "Ana"
