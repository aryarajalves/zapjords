from schemas_domain.task_board import TaskAttachmentSchema, TaskChecklistItemSchema


def test_task_checklist_item_schema_suporta_in_progress():
    item = TaskChecklistItemSchema(id="chk-1", text="Corrigir modal", done=False, in_progress=True)
    dumped = item.model_dump()
    assert dumped["in_progress"] is True
    assert dumped["done"] is False

    default_item = TaskChecklistItemSchema(id="chk-2", text="Outro item")
    assert default_item.in_progress is False


def test_task_attachment_schema_suporta_resolved_e_vinculo_checklist():
    att = TaskAttachmentSchema(
        id="att-1",
        name="print.png",
        url="https://cdn.exemplo.com/print.png",
        resolved=True,
        checklist_item_id="chk-1",
    )
    dumped = att.model_dump()
    assert dumped["resolved"] is True
    assert dumped["checklist_item_id"] == "chk-1"

    default_att = TaskAttachmentSchema(
        id="att-2",
        name="print2.png",
        url="/static/uploads/print2.png",
    )
    assert default_att.resolved is False
    assert default_att.checklist_item_id is None
