import csv
import io


def stream_trigger_failures_csv(query, chunk_size: int = 200):
    """Gera CSV de falhas de disparo em streaming com yield_per para evitar pico de RAM."""
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["Telefone", "Motivo da Falha", "Data"])
    yield buf.getvalue()
    buf.seek(0)
    buf.truncate(0)

    count = 0
    for fail in query.yield_per(500):
        dt = fail.updated_at or fail.timestamp
        writer.writerow([
            fail.phone_number,
            fail.failure_reason or "Erro desconhecido",
            dt.strftime("%d/%m/%Y %H:%M:%S") if dt else "-",
        ])
        count += 1
        if count % chunk_size == 0:
            yield buf.getvalue()
            buf.seek(0)
            buf.truncate(0)

    rem = buf.getvalue()
    if rem:
        yield rem
