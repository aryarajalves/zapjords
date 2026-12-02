import React, { useEffect, useState } from 'react';
import { FiBookOpen, FiClock, FiPlus, FiRefreshCw, FiTrash2 } from 'react-icons/fi';
import { API_URL } from '../../../../config';
import { fetchWithAuth } from '../../../../AuthContext';
import { useClient } from '../../../../contexts/ClientContext';

const ACCESS_DURATION_OPTIONS = [
  { value: 'lifetime', label: 'Vitalício (Sem expirar)' },
  { value: '1_month', label: '1 Mês (30 dias)' },
  { value: '3_months', label: '3 Meses (90 dias)' },
  { value: '6_months', label: '6 Meses (180 dias)' },
  { value: '1_year', label: '1 Ano (365 dias)' },
  { value: '2_years', label: '2 Anos (730 dias)' },
  { value: '3_years', label: '3 Anos (1095 dias)' },
];

function extractCoursesList(rawResult) {
  if (!rawResult) return [];
  const candidate = Array.isArray(rawResult)
    ? rawResult
    : rawResult.courses || rawResult.items || rawResult.data || [];
  if (!Array.isArray(candidate)) return [];
  return candidate
    .filter((c) => c && (c.id !== undefined || c.course_id !== undefined))
    .map((c) => ({
      id: c.id ?? c.course_id,
      title: c.title || c.name || `Curso #${c.id ?? c.course_id}`,
    }));
}

function normalizeInitialList(value) {
  if (Array.isArray(value)) return value;
  if (typeof value === 'string' && value.trim().startsWith('[')) {
    try {
      const parsed = JSON.parse(value);
      if (Array.isArray(parsed)) {
        return parsed.map((item) =>
          typeof item === 'object' && item !== null
            ? item
            : { course_id: Number(item) || item, access_duration: 'lifetime' }
        );
      }
    } catch {
      return [];
    }
  }
  return [];
}

export default function McpCourseAccessField({
  serverId,
  hasListCoursesTool,
  value,
  onChange,
  hasCourseAccessField = true,
}) {
  const { activeClient } = useClient();
  const [courses, setCourses] = useState([]);
  const [loadingCourses, setLoadingCourses] = useState(false);
  const [manualMode, setManualMode] = useState({});

  const courseList = normalizeInitialList(value);

  const loadCourses = async () => {
    setLoadingCourses(true);
    try {
      if (serverId && hasListCoursesTool) {
        const res = await fetchWithAuth(`${API_URL}/mcp-servers/${serverId}/call-tool`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ tool_name: 'list_courses', arguments: {} }),
        });
        if (res.ok) {
          const data = await res.json();
          const parsed = extractCoursesList(data?.result);
          if (parsed.length > 0) {
            setCourses(parsed);
            return;
          }
        }
      }

      if (activeClient?.id) {
        const fallbackRes = await fetchWithAuth(`${API_URL}/settings/platform-courses`, {}, activeClient.id);
        if (fallbackRes.ok) {
          const fallbackData = await fallbackRes.json();
          const parsed = extractCoursesList(fallbackData?.courses);
          setCourses(parsed);
        }
      }
    } catch {
      setCourses([]);
    } finally {
      setLoadingCourses(false);
    }
  };

  useEffect(() => {
    loadCourses();
  }, [serverId, hasListCoursesTool, activeClient?.id]);

  const handleAdd = () => {
    const defaultId = courses.length > 0 ? courses[0].id : 1;
    onChange([...courseList, { course_id: defaultId, access_duration: 'lifetime' }]);
  };

  const handleRemove = (idx) => {
    onChange(courseList.filter((_, i) => i !== idx));
  };

  const handleItemChange = (idx, field, val) => {
    onChange(
      courseList.map((item, i) =>
        i === idx
          ? { ...item, [field]: field === 'course_id' ? (parseInt(val, 10) || '') : val }
          : item
      )
    );
  };

  return (
    <div className="bg-emerald-500/[0.04] border border-emerald-500/15 rounded-xl p-3 space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-400">
          <FiBookOpen size={13} />
          <span>Cursos Liberados ({courseList.length})</span>
          {courses.length > 0 && (
            <span className="text-[9px] bg-emerald-500/15 text-emerald-400 px-2 py-0.5 rounded-full">
              {courses.length} disponíveis
            </span>
          )}
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadCourses}
            disabled={loadingCourses}
            className="flex items-center gap-1 text-[10px] text-gray-400 hover:text-emerald-400 cursor-pointer"
          >
            <FiRefreshCw size={11} className={loadingCourses ? 'animate-spin' : ''} />
            <span>{loadingCourses ? 'Carregando...' : 'Recarregar Cursos'}</span>
          </button>
          <button
            type="button"
            onClick={handleAdd}
            className="flex items-center gap-1 px-2.5 py-1 text-[10px] font-bold bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-400 rounded-lg border border-emerald-500/25 cursor-pointer"
          >
            <FiPlus size={12} />
            <span>Adicionar Curso</span>
          </button>
        </div>
      </div>

      {courseList.length === 0 ? (
        <div className="text-[11px] text-gray-400 text-center py-2.5 border border-dashed border-white/10 rounded-lg">
          Nenhum curso selecionado. Clique em <strong>Adicionar Curso</strong> para liberar um ou mais cursos.
        </div>
      ) : (
        <div className="space-y-2">
          {courseList.map((item, idx) => {
            const isManual = manualMode[idx];
            return (
              <div
                key={idx}
                className="flex flex-col sm:flex-row items-stretch sm:items-center gap-2 bg-white/5 border border-white/10 rounded-lg p-2"
              >
                <div className="flex-1 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="text-[9px] font-bold uppercase text-gray-400">Curso #{idx + 1}</span>
                    {courses.length > 0 && (
                      <button
                        type="button"
                        onClick={() => setManualMode((p) => ({ ...p, [idx]: !p[idx] }))}
                        className="text-[9px] text-emerald-400 hover:underline cursor-pointer"
                      >
                        {isManual ? 'Selecionar da Lista' : 'Digitar ID Manual'}
                      </button>
                    )}
                  </div>

                  {courses.length > 0 && !isManual ? (
                    <select
                      aria-label={`Curso liberado ${idx + 1}`}
                      value={item.course_id ?? ''}
                      onChange={(e) => handleItemChange(idx, 'course_id', e.target.value)}
                      className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-[#0f172a] border border-white/10 text-white outline-none"
                    >
                      <option value="">-- Selecione um Curso --</option>
                      {courses.map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.title} (ID: {c.id})
                        </option>
                      ))}
                    </select>
                  ) : (
                    <input
                      type="number"
                      min="1"
                      aria-label={`ID do curso ${idx + 1}`}
                      value={item.course_id ?? ''}
                      onChange={(e) => handleItemChange(idx, 'course_id', e.target.value)}
                      placeholder="ID do curso"
                      className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-[#0f172a] border border-white/10 text-white outline-none"
                    />
                  )}
                </div>

                {hasCourseAccessField && (
                  <div className="w-full sm:w-52 space-y-1">
                    <span className="text-[9px] font-bold uppercase text-gray-400 flex items-center gap-1">
                      <FiClock size={10} className="text-emerald-400" /> Disponibilidade
                    </span>
                    <select
                      aria-label={`Tempo de acesso do curso ${idx + 1}`}
                      value={item.access_duration || 'lifetime'}
                      onChange={(e) => handleItemChange(idx, 'access_duration', e.target.value)}
                      className="w-full px-2.5 py-1.5 text-xs rounded-lg bg-[#0f172a] border border-white/10 text-white outline-none"
                    >
                      {ACCESS_DURATION_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <button
                  type="button"
                  onClick={() => handleRemove(idx)}
                  aria-label={`Remover curso ${idx + 1}`}
                  className="p-1.5 text-gray-400 hover:text-red-400 hover:bg-red-500/10 rounded-lg self-end sm:self-center cursor-pointer"
                >
                  <FiTrash2 size={14} />
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
