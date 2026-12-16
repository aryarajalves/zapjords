import { describe, it, expect } from 'vitest';
import { generateWebhookPayload } from './index';

describe('generateWebhookPayload - LiveFlow', () => {
  it('coloca nome, e-mail e telefone dentro de "lead" (formato do parser LiveFlow)', () => {
    const p = generateWebhookPayload('liveflow', 'clicked_whatsapp', 29);
    expect(p.event).toBe('clicked_whatsapp');
    expect(p.status).toBe('clicou_no_whatsapp');
    expect(p.test).toBe(false);
    expect(p.lead.name).toBe('Contato Teste 30');
    expect(p.lead.email).toBe('teste.contato30@example.com');
    expect(p.lead.phone).toMatch(/^\+5511/);
    expect(p.lead.clicked_whatsapp).toBe(true);
  });

  it('inclui a mensagem do chat no evento sent_chat_message', () => {
    const p = generateWebhookPayload('liveflow', 'sent_chat_message', 0);
    expect(p.extra.chat_message).toBeTruthy();
  });

  it('payload padrão traz os campos planos (plataformas sem gerador dedicado)', () => {
    const p = generateWebhookPayload('plataforma_desconhecida', 'evento', 0);
    expect(p.name).toBe('Contato Teste 1');
    expect(p.phone).toMatch(/^\+5511/);
  });
});

describe('generateWebhookPayload - formatos reais de formulários e quiz', () => {
  it('Bússola Quiz usa nome_completo, whatsapp e bloco data', () => {
    const p = generateWebhookPayload('bussola_quiz', 'checkout_pre_populado', 0);
    expect(p.tipo).toBe('checkout_pre_populado');
    expect(p.nome_completo).toBe('Contato Teste 1');
    expect(p.data.custom_fields.numero).toContain('(11)');
    expect(p.nascimento.ano).toBeTruthy();
  });

  it('YayForms envia response.answers indexado por campo', () => {
    const p = generateWebhookPayload('yayforms', 'formulario', 0);
    const answers = Object.values(p.response.answers);
    expect(answers.map(a => a.content)).toContain('Contato Teste 1');
    expect(answers.every(a => a.fieldTitle && a.answerId)).toBe(true);
  });

  it('Formulário Personalizado envia answers question/answer com is_test false', () => {
    const p = generateWebhookPayload('formulario_personalizado', 'formulario', 0);
    expect(p.event).toBe('form_submission');
    expect(p.is_test).toBe(false);
    expect(p.answers[0]).toEqual({ question: 'Qual é o seu nome completo?', answer: 'Contato Teste 1' });
  });

  it('Formulário Personalizado gera lembrete de reunião', () => {
    const p = generateWebhookPayload('formulario_personalizado', 'booking_reminder_morning', 0);
    expect(p.event).toBe('booking_reminder_morning');
    expect(p.reminder_type).toBe('morning');
  });

  it('Hotmart Club traz o aluno em data.user', () => {
    const p = generateWebhookPayload('hotmart', 'CLUB_FIRST_ACCESS', 0);
    expect(p.data.user.email).toBe('teste.contato1@example.com');
    expect(p.data.purchase).toBeUndefined();
  });
});
