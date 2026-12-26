import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';

export async function fetchWebhookHistoryPage({
  clientId,
  integrationId,
  page = 1,
  limit = 20,
  status = '',
  search = '',
  date = '',
  dateFrom = '',
  dateTo = '',
  mapping = '',
  delivery = '',
  manychatStatus = '',
  stressTest = false
}) {
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
    status: status || '',
    search: search || ''
  });
  if (dateFrom || dateTo) {
    if (dateFrom) params.set('date_from', dateFrom);
    if (dateTo) params.set('date_to', dateTo);
  } else if (date) {
    params.set('date', date);
  }
  if (mapping) params.set('mapping', mapping);
  if (delivery) params.set('delivery_status', delivery);
  if (manychatStatus) params.set('manychat_status', manychatStatus);
  if (stressTest) params.set('stress_test', 'only');

  const res = await fetchWithAuth(
    `${API_URL}/webhook-integrations/${integrationId}/history?${params.toString()}`,
    {},
    clientId
  );
  if (!res.ok) return null;
  const data = await res.json();
  if (Array.isArray(data)) {
    return { items: data, total: data.length, totalPages: 1, eventTypes: [] };
  }
  const items = data.items || [];
  return {
    items,
    total: data.total ?? items.length,
    totalPages: data.total_pages || 1,
    eventTypes: data.event_types || []
  };
}

export function exportWebhookHistoryJson(webhookHistory, integration) {
  if (!webhookHistory.length) return false;
  const dataStr = 'data:text/json;charset=utf-8,' + encodeURIComponent(JSON.stringify(webhookHistory, null, 2));
  const downloadAnchorNode = document.createElement('a');
  downloadAnchorNode.setAttribute('href', dataStr);
  downloadAnchorNode.setAttribute('download', `historico_${integration?.name || 'webhook'}.json`);
  document.body.appendChild(downloadAnchorNode);
  downloadAnchorNode.click();
  downloadAnchorNode.remove();
  return true;
}
