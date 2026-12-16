import { describe, it, expect } from 'vitest';
import { EVENT_TYPES, PLATFORM_EVENT_TYPES, BODY_VAR_OPTIONS } from './constants';
import { PLATFORM_OPTIONS } from './components/IntegrationFormModal/constants';
import { EVENT_HINTS } from './components/MappingsConfig/MappingItem/eventHints';
import { CHANNEL_BADGES } from '../SalesKanban/utils/kanbanCardUtils';

describe('LiveFlow Integration Constants and Platform Configuration', () => {
  it('should include LiveFlow in PLATFORM_OPTIONS with proper label', () => {
    const platform = PLATFORM_OPTIONS.find(p => p.value === 'liveflow');
    expect(platform).toBeDefined();
    expect(platform?.label).toBe('LiveFlow');
  });

  it('should include all 6 LiveFlow events in EVENT_TYPES', () => {
    const expectedEvents = [
      'lead_registered',
      'saw_offer',
      'clicked_offer',
      'clicked_whatsapp',
      'watched_end',
      'sent_chat_message',
    ];
    for (const ev of expectedEvents) {
      const found = EVENT_TYPES.find(e => e.value === ev);
      expect(found).toBeDefined();
      expect(found?.label).toContain('LiveFlow');
    }
  });

  it('should define allowed event types for liveflow platform', () => {
    expect(PLATFORM_EVENT_TYPES.liveflow).toBeDefined();
    expect(PLATFORM_EVENT_TYPES.liveflow).toEqual(
      expect.arrayContaining([
        'lead_registered',
        'saw_offer',
        'clicked_offer',
        'clicked_whatsapp',
        'watched_end',
        'sent_chat_message',
        'outros',
      ])
    );
  });

  it('should include LiveFlow variables in BODY_VAR_OPTIONS', () => {
    const varKeys = BODY_VAR_OPTIONS.map(v => v.value);
    expect(varKeys).toContain('webinar_title');
    expect(varKeys).toContain('webinar_slug');
    expect(varKeys).toContain('webinar_id');
    expect(varKeys).toContain('watch_time_formatted');
    expect(varKeys).toContain('watch_time_seconds');
    expect(varKeys).toContain('chat_message');
    expect(varKeys).toContain('status_label');
    expect(varKeys).toContain('utm_source');
    expect(varKeys).toContain('saw_offer');
    expect(varKeys).toContain('clicked_offer');
    expect(varKeys).toContain('clicked_whatsapp');
  });

  it('should define descriptive hints for all LiveFlow events', () => {
    expect(EVENT_HINTS.lead_registered).toContain('LiveFlow');
    expect(EVENT_HINTS.saw_offer).toContain('LiveFlow');
    expect(EVENT_HINTS.clicked_offer).toContain('LiveFlow');
    expect(EVENT_HINTS.clicked_whatsapp).toContain('LiveFlow');
    expect(EVENT_HINTS.watched_end).toContain('LiveFlow');
    expect(EVENT_HINTS.sent_chat_message).toContain('chat_message');
  });

  it('should include LiveFlow channel badge in Kanban utils', () => {
    expect(CHANNEL_BADGES.liveflow).toBeDefined();
    expect(CHANNEL_BADGES.liveflow.label).toBe('LiveFlow');
  });
});
