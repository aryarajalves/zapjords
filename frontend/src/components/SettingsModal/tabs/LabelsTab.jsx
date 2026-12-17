import React, { useState, useEffect, useMemo } from 'react';
import { FiTag, FiSearch } from 'react-icons/fi';
import { toast } from 'react-hot-toast';
import { API_URL } from '../../../config';
import {
    LabelForm, LabelCard, LabelRow, LabelsPagination, DeleteLabelModal, TransferLabelModal, LabelUsageModal,
    LabelFolderBar, LabelsToolbar, FolderFormModal, DeleteFolderModal, useLabelFolders,
    filterAndSortLabels, foldersByLabel, isUnused, ALL_FOLDERS, NO_FOLDER,
} from './labels';

const ITEMS_PER_PAGE = 20;
const VIEW_STORAGE_KEY = 'labels_view_mode';

const LabelsTab = ({ user, activeClient }) => {
    const [labels, setLabels] = useState([]);
    const [name, setName] = useState('');
    const [color, setColor] = useState('#3B82F6');
    const [loading, setLoading] = useState(false);
    const [loadingList, setLoadingList] = useState(true);
    const [editingLabel, setEditingLabel] = useState(null);

    // Filtro de Pesquisa e Paginação
    const [searchTerm, setSearchTerm] = useState('');
    const [currentPage, setCurrentPage] = useState(1);

    // Controle do Modal de Deleção
    const [labelToDelete, setLabelToDelete] = useState(null);
    const [labelUsage, setLabelUsage] = useState(null);
    const [deletingId, setDeletingId] = useState(null);

    // Controle do Modal de Transferência de Contatos
    const [labelToTransfer, setLabelToTransfer] = useState(null);
    const [isTransferring, setIsTransferring] = useState(false);

    // Pastas, visualização, filtro "Sem uso" e ordenação
    const [folderFilter, setFolderFilter] = useState(ALL_FOLDERS);
    const [view, setView] = useState(() => localStorage.getItem(VIEW_STORAGE_KEY) || 'cards');
    const [onlyUnused, setOnlyUnused] = useState(false);
    const [sort, setSort] = useState('name');
    const [folderModal, setFolderModal] = useState({ open: false, folder: null });
    const [folderToDelete, setFolderToDelete] = useState(null);

    const getHeaders = () => {
        const token = localStorage.getItem('token');
        const clientId = activeClient?.id || user?.client_id || '';
        return {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${token}`,
            'X-Client-ID': String(clientId)
        };
    };

    const fetchLabels = async () => {
        setLoadingList(true);
        try {
            const response = await fetch(`${API_URL}/chat/labels/details`, {
                headers: getHeaders()
            });
            if (response.ok) {
                const data = await response.json();
                setLabels(data);
                fetchFolders();
            } else {
                toast.error("Erro ao buscar marcadores.");
            }
        } catch (error) {
            console.error(error);
            toast.error("Falha na comunicação com o servidor.");
        } finally {
            setLoadingList(false);
        }
    };

    const clientKey = activeClient?.id || user?.client_id;
    const {
        folders, savingFolder, fetchFolders, createFolder, renameFolder, deleteFolder, addLabelsToFolder, setLabelFolders,
    } = useLabelFolders(getHeaders, clientKey);
    const labelFoldersMap = useMemo(() => foldersByLabel(folders), [folders]);

    useEffect(() => {
        if (activeClient?.id || user?.client_id) {
            fetchLabels();
        } else {
            setLoadingList(false);
        }
    }, [activeClient?.id, user?.client_id]);

    // Se a pasta escolhida for excluída, volta para "Todas"
    useEffect(() => {
        if (![ALL_FOLDERS, NO_FOLDER].includes(folderFilter) && !folders.some((f) => String(f.id) === String(folderFilter))) {
            setFolderFilter(ALL_FOLDERS);
        }
    }, [folders, folderFilter]);

    // Busca por nome, pasta, "Sem uso" e ordenação
    const filteredLabels = useMemo(
        () => filterAndSortLabels(labels, { search: searchTerm, folderFilter, folders, onlyUnused, sort }),
        [labels, searchTerm, folderFilter, folders, onlyUnused, sort]
    );
    const noFolderCount = labels.filter((l) => !(labelFoldersMap[l.id] || []).length).length;
    const unusedCount = labels.filter(isUnused).length;
    const hasListFilter = !!searchTerm || onlyUnused || folderFilter !== ALL_FOLDERS;

    const handleViewChange = (value) => {
        setView(value);
        localStorage.setItem(VIEW_STORAGE_KEY, value);
    };

    const handleSaveFolder = async (folderName) => {
        const ok = folderModal.folder
            ? await renameFolder(folderModal.folder.id, folderName)
            : await createFolder(folderName);
        if (ok) setFolderModal({ open: false, folder: null });
    };

    const handleDeleteFolder = async () => {
        if (!folderToDelete) return;
        const ok = await deleteFolder(folderToDelete.id);
        if (ok) setFolderToDelete(null);
    };

    const handleDropLabel = (folder, labelId) => {
        if ((folder.label_ids || []).includes(labelId)) {
            toast('A etiqueta já está nessa pasta.');
            return;
        }
        addLabelsToFolder(folder.id, [labelId], folder.name);
    };

    const handleSaveLabelFolders = (label, folderIds) => setLabelFolders(label.id, folderIds);

    const resetListFilters = () => {
        setSearchTerm('');
        setOnlyUnused(false);
        setFolderFilter(ALL_FOLDERS);
    };

    // Ajusta a página atual se a lista diminuir de tamanho
    const totalPages = Math.ceil(filteredLabels.length / ITEMS_PER_PAGE) || 1;
    useEffect(() => {
        if (currentPage > totalPages) {
            setCurrentPage(totalPages);
        }
    }, [totalPages, currentPage]);

    // Sempre volta para a página 1 ao digitar na busca
    useEffect(() => {
        setCurrentPage(1);
    }, [searchTerm, folderFilter, onlyUnused, sort]);

    const handleSaveLabel = async (e) => {
        if (e && typeof e.preventDefault === 'function') {
            e.preventDefault();
        }
        const cleanName = name.trim();
        if (!cleanName) {
            toast.error("Por favor, digite o nome da etiqueta.");
            return;
        }
        if (cleanName.length > 25) {
            toast.error("O nome da etiqueta deve ter no máximo 25 caracteres.");
            return;
        }

        const isEditing = editingLabel !== null;
        
        // Validação de unicidade case-insensitive preventiva
        const duplicate = labels.find(l => 
            l.name?.trim().toLowerCase() === cleanName.toLowerCase() &&
            (!isEditing || l.id !== editingLabel.id)
        );
        if (duplicate) {
            toast.error("Já existe uma etiqueta com este nome.");
            return;
        }

        setLoading(true);
        try {
            const method = isEditing ? 'PUT' : 'POST';
            const url = isEditing 
                ? `${API_URL}/chat/labels/${editingLabel.id}`
                : `${API_URL}/chat/labels`;

            const response = await fetch(url, {
                method: method,
                headers: getHeaders(),
                body: JSON.stringify({
                    name: name.trim(),
                    color: color
                })
            });

            if (response.ok) {
                const saved = await response.json().catch(() => ({}));
                const updatedConfigs = saved?.updated_configs || 0;
                toast.success(
                    isEditing
                        ? (updatedConfigs > 0
                            ? `Etiqueta atualizada! Nome trocado também em ${updatedConfigs} configuração(ões).`
                            : "Etiqueta atualizada com sucesso!")
                        : "Etiqueta criada com sucesso!"
                );
                setName('');
                setColor('#3B82F6');
                setEditingLabel(null);
                fetchLabels();
            } else {
                const err = await response.json();
                toast.error(err.detail || `Falha ao ${isEditing ? 'atualizar' : 'criar'} etiqueta.`);
            }
        } catch (error) {
            console.error(error);
            toast.error("Erro ao conectar com o servidor.");
        } finally {
            setLoading(false);
        }
    };

    const handleDeleteLabel = async () => {
        if (!labelToDelete) return;
        setDeletingId(labelToDelete.id || labelToDelete.name);
        try {
            const url = labelToDelete.id > 0
                ? `${API_URL}/chat/labels/${labelToDelete.id}`
                : `${API_URL}/chat/labels/0?name=${encodeURIComponent(labelToDelete.name)}`;

            const response = await fetch(url, {
                method: 'DELETE',
                headers: getHeaders()
            });

            if (response.ok) {
                toast.success("Etiqueta excluída com sucesso!");
                setLabelToDelete(null);
                fetchLabels();
            } else {
                const err = await response.json();
                toast.error(err.detail || "Falha ao excluir etiqueta.");
            }
        } catch (error) {
            console.error(error);
            toast.error("Erro ao conectar com o servidor.");
        } finally {
            setDeletingId(null);
        }
    };

    const handleTransferLabel = async (targetLabel, action, updateConfigs = false) => {
        if (!labelToTransfer) return;
        setIsTransferring(true);
        try {
            const response = await fetch(`${API_URL}/chat/labels/transfer`, {
                method: 'POST',
                headers: getHeaders(),
                body: JSON.stringify({
                    source_label: labelToTransfer.name,
                    target_label: targetLabel,
                    action: action,
                    update_configs: updateConfigs
                })
            });

            if (response.ok) {
                const data = await response.json();
                const configsText = data.updated_configs
                    ? ` ${data.updated_configs === 1 ? '1 configuração atualizada' : `${data.updated_configs} configurações atualizadas`}.`
                    : '';
                const deletedText = data.source_deleted ? ` Etiqueta "${data.source_label}" excluída.` : '';
                toast.success(`${data.message || "Contatos transferidos com sucesso!"}${configsText}${deletedText}`);
                setLabelToTransfer(null);
                fetchLabels();
            } else {
                const err = await response.json();
                toast.error(err.detail || "Falha ao transferir contatos.");
            }
        } catch (error) {
            console.error(error);
            toast.error("Erro ao conectar com o servidor.");
        } finally {
            setIsTransferring(false);
        }
    };

    const handleStartEdit = (label) => {
        setEditingLabel(label);
        setName(label.name);
        setColor(label.color);
    };

    // Marcadores paginados da página ativa (máximo 20)
    const paginatedLabels = filteredLabels.slice(
        (currentPage - 1) * ITEMS_PER_PAGE,
        currentPage * ITEMS_PER_PAGE
    );

    const itemProps = (label) => ({
        onEdit: handleStartEdit,
        onDelete: setLabelToDelete,
        onTransfer: setLabelToTransfer,
        onShowUsage: setLabelUsage,
        labelFolders: labelFoldersMap[label.id] || [],
        allFolders: folders,
        onSaveFolders: handleSaveLabelFolders,
        savingFolder,
    });

    return (
        <div className="space-y-6">
            <div>
                <h3 className="text-lg font-bold text-gray-800 dark:text-white flex items-center gap-2">
                    <FiTag className="text-blue-500" />
                    Gerenciar Marcadores / Etiquetas
                </h3>
                <p className="text-xs text-gray-500 dark:text-gray-400 mt-1">
                    Cadastro único: a mesma etiqueta vale para o contato e para as conversas dele. Criar, renomear ou excluir aqui reflete nos dois.
                </p>
            </div>

            {/* Form de Criação / Edição */}
            <LabelForm
                name={name}
                setName={setName}
                color={color}
                setColor={setColor}
                editingLabel={editingLabel}
                setEditingLabel={setEditingLabel}
                handleSaveLabel={handleSaveLabel}
                loading={loading}
                onTransfer={setLabelToTransfer}
            />

            {/* Listagem de Marcadores */}
            <div className="space-y-3">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5">
                    <div className="flex items-center gap-2">
                        <h4 className="text-sm font-bold text-gray-700 dark:text-gray-300">
                            Marcadores Cadastrados
                        </h4>
                        {labels.length > 0 && (
                            <span className="text-xs font-semibold text-gray-500 dark:text-gray-400 bg-gray-100 dark:bg-white/5 px-2.5 py-1 rounded-full">
                                {filteredLabels.length}
                                {hasListFilter && filteredLabels.length !== labels.length ? ` de ${labels.length}` : ''}{' '}
                                {filteredLabels.length === 1 ? 'marcador' : 'marcadores'}
                            </span>
                        )}
                    </div>

                    {labels.length > 0 && (
                        <div className="relative w-full sm:w-60">
                            <FiSearch className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400 text-xs" />
                            <input
                                id="input-filter-labels-list"
                                type="text"
                                placeholder="Filtrar marcadores..."
                                value={searchTerm}
                                onChange={(e) => setSearchTerm(e.target.value)}
                                className="w-full pl-8 pr-7 py-1.5 bg-gray-50 dark:bg-white/5 border border-gray-200 dark:border-white/10 text-gray-800 dark:text-white rounded-xl text-xs font-medium focus:outline-none focus:ring-2 focus:ring-blue-500 placeholder-gray-400"
                            />
                            {searchTerm && (
                                <button
                                    type="button"
                                    onClick={() => setSearchTerm('')}
                                    className="absolute right-2.5 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-200 text-xs font-bold"
                                    title="Limpar filtro"
                                >
                                    ✕
                                </button>
                            )}
                        </div>
                    )}
                </div>

                {labels.length > 0 && (
                    <>
                        <LabelFolderBar
                            folders={folders}
                            totalCount={labels.length}
                            noFolderCount={noFolderCount}
                            selected={folderFilter}
                            onSelect={setFolderFilter}
                            onCreate={() => setFolderModal({ open: true, folder: null })}
                            onRename={(folder) => setFolderModal({ open: true, folder })}
                            onDelete={setFolderToDelete}
                            onDropLabel={handleDropLabel}
                        />
                        <LabelsToolbar
                            view={view}
                            onViewChange={handleViewChange}
                            onlyUnused={onlyUnused}
                            onOnlyUnusedChange={setOnlyUnused}
                            sort={sort}
                            onSortChange={setSort}
                            unusedCount={unusedCount}
                        />
                    </>
                )}

                {loadingList ? (
                    <div className="flex flex-col items-center justify-center py-12 text-gray-400">
                        <svg className="animate-spin h-8 w-8 text-blue-500 mb-3" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                            <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                            <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                        </svg>
                        <span className="text-xs">Carregando marcadores...</span>
                    </div>
                ) : labels.length === 0 ? (
                    <div className="text-center py-12 bg-slate-900/40 backdrop-blur-md p-8 rounded-2xl border border-dashed border-white/5 shadow-inner flex flex-col items-center justify-center gap-2">
                        <div className="w-12 h-12 rounded-2xl bg-green-500/5 flex items-center justify-center border border-green-500/10 mb-2 shadow-lg shadow-green-500/5">
                            <FiTag className="text-green-400" size={20} />
                        </div>
                        <p className="text-xs font-black uppercase text-slate-300 tracking-wider">Nenhum Marcador Criado</p>
                        <p className="text-[10px] font-bold text-slate-500 max-w-[200px]">Crie o seu primeiro marcador utilizando o painel de cadastro acima.</p>
                    </div>
                ) : filteredLabels.length === 0 ? (
                    <div className="text-center py-8 bg-gray-50/50 dark:bg-white/5 rounded-2xl border border-dashed border-gray-200 dark:border-white/10 p-4">
                        <p className="text-xs text-gray-500 dark:text-gray-400">
                            {searchTerm
                                ? <>Nenhum marcador encontrado com o termo "<strong className="text-gray-700 dark:text-gray-200">{searchTerm}</strong>".</>
                                : 'Nenhum marcador nesta seleção.'}
                        </p>
                        <button
                            type="button"
                            onClick={resetListFilters}
                            className="mt-2 text-xs font-semibold text-blue-500 hover:underline cursor-pointer"
                        >
                            Limpar filtros
                        </button>
                    </div>
                ) : (
                    <>
                        {view === 'list' ? (
                            <div className="rounded-xl border border-gray-100 dark:border-white/5 divide-y divide-gray-100 dark:divide-white/5">
                                {paginatedLabels.map((label) => (
                                    <LabelRow key={`${label.id}-${label.name}`} label={label} {...itemProps(label)} />
                                ))}
                            </div>
                        ) : (
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                                {paginatedLabels.map((label) => (
                                    <LabelCard key={`${label.id}-${label.name}`} label={label} {...itemProps(label)} />
                                ))}
                            </div>
                        )}

                        {/* Paginação com no máximo 20 marcadores por página */}
                        <LabelsPagination
                            currentPage={currentPage}
                            totalPages={totalPages}
                            totalItems={filteredLabels.length}
                            itemsPerPage={ITEMS_PER_PAGE}
                            onPageChange={setCurrentPage}
                        />
                    </>
                )}
            </div>

            {/* Modal de Confirmação de Exclusão */}
            <DeleteLabelModal
                labelToDelete={labelToDelete}
                onClose={() => setLabelToDelete(null)}
                onConfirm={handleDeleteLabel}
                deletingId={deletingId}
            />

            {/* Onde a etiqueta está configurada */}
            <LabelUsageModal label={labelUsage} onClose={() => setLabelUsage(null)} />

            {/* Pastas: criar/renomear e excluir */}
            <FolderFormModal
                open={folderModal.open}
                folder={folderModal.folder}
                saving={savingFolder}
                onClose={() => setFolderModal({ open: false, folder: null })}
                onSave={handleSaveFolder}
            />
            <DeleteFolderModal
                folder={folderToDelete}
                saving={savingFolder}
                onClose={() => setFolderToDelete(null)}
                onConfirm={handleDeleteFolder}
            />

            {/* Modal de Transferência de Contatos */}
            <TransferLabelModal
                labelToTransfer={labelToTransfer}
                labels={labels}
                onClose={() => setLabelToTransfer(null)}
                onConfirm={handleTransferLabel}
                loading={isTransferring}
            />
        </div>
    );
};

export default LabelsTab;
