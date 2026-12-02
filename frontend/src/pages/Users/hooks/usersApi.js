import { API_URL } from '../../../config';
import { fetchWithAuth } from '../../../AuthContext';
import { toast } from 'react-hot-toast';

export async function fetchUsersPage({ page, limit, search, role }) {
    try {
        const params = new URLSearchParams({
            page: String(page),
            limit: String(limit)
        });
        if (search && search.trim()) params.set('search', search.trim());
        if (role && role !== 'all') params.set('role', role);

        const res = await fetchWithAuth(`${API_URL}/auth/users?${params.toString()}`);
        if (res.ok) {
            const data = await res.json();
            if (Array.isArray(data)) {
                return { items: data, total: data.length };
            }
            const items = data.items || [];
            return { items, total: data.total ?? items.length };
        }
    } catch (err) {
        console.error('Error fetching users:', err);
        toast.error('Erro ao carregar usuários.');
    }
    return null;
}

export async function fetchInvitationsPage({ page, limit }) {
    try {
        const params = new URLSearchParams({
            page: String(page),
            limit: String(limit)
        });
        const res = await fetchWithAuth(`${API_URL}/auth/invitations?${params.toString()}`);
        if (res.ok) {
            const data = await res.json();
            if (Array.isArray(data)) {
                return { items: data, total: data.length };
            }
            const items = data.items || [];
            return { items, total: data.total ?? items.length };
        }
    } catch (err) {
        console.error('Error fetching invitations:', err);
        toast.error('Erro ao carregar convites.');
    }
    return null;
}

export async function fetchClientsList() {
    try {
        const res = await fetchWithAuth(`${API_URL}/clients/`);
        if (res.ok) {
            const data = await res.json();
            return Array.isArray(data) ? data : (data.items || []);
        }
    } catch (err) {
        console.error('Error fetching clients:', err);
    }
    return null;
}
