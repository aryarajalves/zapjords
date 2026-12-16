import { useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';

import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';

export const PLATFORM_CONFIG = {
    comunidade: {
        label: 'Criar conta na Comunidade',
        createTool: 'create_student',
        defaultPrefix: 'comunidade',
        nodeType: 'communityAccountNode',
    },
    bussola: {
        label: 'Criar conta no App da Bússola',
        createTool: 'criar_usuario',
        defaultPrefix: 'bussola',
        nodeType: 'bussolaAccountNode',
    },
};

export const COMMUNITY_DURATION_OPTIONS = [
    { value: '7_days', label: '7 dias' },
    { value: '1_month', label: '1 mês' },
    { value: '6_months', label: '6 meses' },
    { value: '1_year', label: '1 ano' },
    { value: 'lifetime', label: 'Ilimitado' },
];

export const BUSSOLA_DAYS_OPTIONS = [
    { value: '7', label: '7 dias' },
    { value: '30', label: '1 mês' },
    { value: '180', label: '6 meses' },
    { value: '365', label: '1 ano' },
    { value: '', label: 'Ilimitado' },
];

/** Converte nós antigos (courseIds + prazo único) para a lista com prazo por curso. */
export const normalizeCourseAccess = (data) => {
    if (Array.isArray(data.courseAccess)) return data.courseAccess;
    const legacy = data.accessDuration || 'lifetime';
    return (data.courseIds || []).map((cid) => ({ course_id: Number(cid) || cid, access_duration: legacy }));
};

/** Filtra os servidores MCP que possuem a tool de criação da plataforma. */
export const filterServersForPlatform = (servers, platform) => {
    const tool = PLATFORM_CONFIG[platform]?.createTool;
    return (servers || []).filter(
        (srv) => srv.is_active !== false && (srv.cached_tools || []).some((t) => t?.name === tool)
    );
};

/** Carrega servidores MCP do cliente e, para a Comunidade, a lista de cursos do servidor escolhido. */
export default function useMcpAccountData(platform, serverId) {
    const [servers, setServers] = useState([]);
    const [loadingServers, setLoadingServers] = useState(false);
    const [courses, setCourses] = useState([]);
    const [loadingCourses, setLoadingCourses] = useState(false);

    useEffect(() => {
        let active = true;
        const load = async () => {
            setLoadingServers(true);
            try {
                const res = await fetchWithAuth(`${API_URL}/mcp-servers?page=1&limit=100`);
                if (!res.ok) throw new Error('Falha ao carregar servidores MCP');
                const data = await res.json();
                if (active) setServers(filterServersForPlatform(data?.items, platform));
            } catch (err) {
                if (active) {
                    setServers([]);
                    toast.error(err.message || 'Falha ao carregar servidores MCP');
                }
            } finally {
                if (active) setLoadingServers(false);
            }
        };
        load();
        return () => { active = false; };
    }, [platform]);

    useEffect(() => {
        if (platform !== 'comunidade' || !serverId) {
            setCourses([]);
            return undefined;
        }
        let active = true;
        const loadCourses = async () => {
            setLoadingCourses(true);
            try {
                const res = await fetchWithAuth(`${API_URL}/mcp-servers/${serverId}/call-tool`, {
                    method: 'POST',
                    body: JSON.stringify({ tool_name: 'list_courses', arguments: { limit: 100 } }),
                });
                if (!res.ok) throw new Error('Falha ao carregar cursos da Comunidade');
                const data = await res.json();
                if (active) setCourses(data?.result?.items || []);
            } catch (err) {
                if (active) {
                    setCourses([]);
                    toast.error(err.message || 'Falha ao carregar cursos da Comunidade');
                }
            } finally {
                if (active) setLoadingCourses(false);
            }
        };
        loadCourses();
        return () => { active = false; };
    }, [platform, serverId]);

    return { servers, loadingServers, courses, loadingCourses };
}
