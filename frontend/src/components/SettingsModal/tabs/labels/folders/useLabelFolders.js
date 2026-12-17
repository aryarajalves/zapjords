import { useCallback, useEffect, useState } from 'react';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../../../config';

/**
 * Pastas de etiquetas (um nível; uma etiqueta pode estar em várias pastas).
 * `getHeaders` devolve os headers com token e X-Client-ID.
 */
const useLabelFolders = (getHeaders, clientKey) => {
    const [folders, setFolders] = useState([]);
    const [loadingFolders, setLoadingFolders] = useState(false);
    const [savingFolder, setSavingFolder] = useState(false);

    const request = useCallback(async (path, options = {}) => {
        const response = await fetch(`${API_URL}${path}`, { headers: getHeaders(), ...options });
        const data = await response.json().catch(() => ({}));
        if (!response.ok) throw new Error(data.detail || 'Falha ao salvar a pasta.');
        return data;
    }, [getHeaders]);

    const fetchFolders = useCallback(async () => {
        setLoadingFolders(true);
        try {
            const data = await request('/chat/label-folders');
            setFolders(Array.isArray(data) ? data.filter((f) => f && Array.isArray(f.label_ids)) : []);
        } catch (error) {
            console.error(error);
        } finally {
            setLoadingFolders(false);
        }
    }, [request]);

    useEffect(() => {
        if (clientKey) fetchFolders();
    }, [clientKey]); // eslint-disable-line react-hooks/exhaustive-deps

    const run = async (fn, successMsg) => {
        setSavingFolder(true);
        try {
            const result = await fn();
            if (successMsg) toast.success(successMsg);
            await fetchFolders();
            return result || true;
        } catch (error) {
            toast.error(error.message || 'Falha ao salvar a pasta.');
            return null;
        } finally {
            setSavingFolder(false);
        }
    };

    const createFolder = (name) => run(
        () => request('/chat/label-folders', { method: 'POST', body: JSON.stringify({ name }) }),
        'Pasta criada!'
    );

    const renameFolder = (folderId, name) => run(
        () => request(`/chat/label-folders/${folderId}`, { method: 'PUT', body: JSON.stringify({ name }) }),
        'Pasta renomeada!'
    );

    const deleteFolder = (folderId) => run(
        () => request(`/chat/label-folders/${folderId}`, { method: 'DELETE' }),
        'Pasta excluída! As etiquetas continuam no cadastro.'
    );

    const addLabelsToFolder = (folderId, labelIds, folderName) => run(
        () => request(`/chat/label-folders/${folderId}/labels`, { method: 'POST', body: JSON.stringify({ label_ids: labelIds }) }),
        folderName ? `Etiqueta adicionada à pasta "${folderName}".` : null
    );

    const setLabelFolders = (labelId, folderIds) => run(
        () => request(`/chat/labels/${labelId}/folders`, { method: 'PUT', body: JSON.stringify({ folder_ids: folderIds }) }),
        'Pastas da etiqueta atualizadas!'
    );

    return {
        folders,
        loadingFolders,
        savingFolder,
        fetchFolders,
        createFolder,
        renameFolder,
        deleteFolder,
        addLabelsToFolder,
        setLabelFolders,
    };
};

export default useLabelFolders;
