import React from 'react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import ChatContactSidebar from './ChatContactSidebar';
import ContactProfileCard from './components/ChatContactSidebar/ContactProfileCard';
import ContactTagsSection from './components/ChatContactSidebar/ContactTagsSection';
import MaximizedNoteModal from './components/ChatContactSidebar/MaximizedNoteModal';
import NewTagModal from './components/ChatContactSidebar/NewTagModal';
import { fetchWithAuth } from '../../AuthContext';

vi.mock('../../AuthContext', () => ({
    fetchWithAuth: vi.fn(),
    useAuth: vi.fn(() => ({ activeClient: { id: 1 } }))
}));

describe('ChatContactSidebar and Subcomponents', () => {
    const mockSelectedConvo = {
        id: 123,
        contact_name: 'Maria Silva',
        phone: '5511999998888',
        assigned_to: '',
        labels: ['VIP', 'Lead Quente']
    };

    const mockAgents = [
        { id: 1, full_name: 'Atendente 1', email: 'atendente1@teste.com' },
        { id: 2, full_name: 'Atendente 2', email: 'atendente2@teste.com' }
    ];

    const defaultProps = {
        selectedConvo: mockSelectedConvo,
        setSelectedConvo: vi.fn(),
        timeLeft24h: '18h 30m',
        handleClose24hWindow: vi.fn(),
        isAssigning: false,
        availableAgents: mockAgents,
        handleAssignConversation: vi.fn(),
        availableLabels: ['VIP', 'Lead Quente', 'Suporte', 'Financeiro'],
        getLabelColor: (tag) => (tag === 'VIP' ? '#EF4444' : '#3B82F6'),
        handleRemoveTag: vi.fn(),
        tagSearchQuery: '',
        setTagSearchQuery: vi.fn(),
        isTagDropdownOpen: false,
        setIsTagDropdownOpen: vi.fn(),
        handleAddTagWithName: vi.fn(),
        privateNote: 'Cliente prefere contato via WhatsApp',
        setPrivateNote: vi.fn(),
        isSavingNote: false,
        handleSaveNote: vi.fn(),
        getFirstName: (name) => name.split(' ')[0]
    };

    beforeEach(() => {
        vi.clearAllMocks();
    });

    describe('Main ChatContactSidebar Integration', () => {
        it('renders contact profile details correctly', () => {
            render(<ChatContactSidebar {...defaultProps} />);
            expect(screen.getByText('Maria Silva')).toBeInTheDocument();
            expect(screen.getByText('5511999998888')).toBeInTheDocument();
            expect(screen.getByText('ID da Conversa: #123')).toBeInTheDocument();
            expect(screen.getByText(/Janela 24h: 18h 30m/i)).toBeInTheDocument();
        });

        it('renders Limpar Conversa button and triggers onOpenClearModal when clicked', () => {
            const onOpenClearModal = vi.fn();
            render(<ChatContactSidebar {...defaultProps} onOpenClearModal={onOpenClearModal} />);
            const clearBtn = screen.getByRole('button', { name: /Limpar Conversa/i });
            expect(clearBtn).toBeInTheDocument();
            fireEvent.click(clearBtn);
            expect(onOpenClearModal).toHaveBeenCalledTimes(1);
        });

        it('allows selecting an agent to assign conversation', () => {
            render(<ChatContactSidebar {...defaultProps} />);
            const select = screen.getByRole('combobox');
            fireEvent.change(select, { target: { value: '2' } });
            expect(defaultProps.handleAssignConversation).toHaveBeenCalledWith('2');
        });

        it('handles private note typing and saving', () => {
            render(<ChatContactSidebar {...defaultProps} />);
            const saveBtn = screen.getByText('Salvar Anotação');
            fireEvent.click(saveBtn);
            expect(defaultProps.handleSaveNote).toHaveBeenCalled();
        });

        it('opens maximized note modal on click', () => {
            render(<ChatContactSidebar {...defaultProps} />);
            const maximizeBtn = screen.getByTitle('Maximizar tela para digitar anotação com mais espaço');
            fireEvent.click(maximizeBtn);
            expect(screen.getByText(/Anotação Privada — Maria Silva/i)).toBeInTheDocument();
        });

        it('renders Mídia, links e docs section and opens modal on click', () => {
            const setIsMediaModalOpen = vi.fn();
            render(
                <ChatContactSidebar
                    {...defaultProps}
                    mediaData={{ total_all: 5, total_media: 3, total_docs: 1, total_links: 1, media: [], docs: [], links: [] }}
                    setIsMediaModalOpen={setIsMediaModalOpen}
                />
            );
            expect(screen.getByText('Mídia, links e docs')).toBeInTheDocument();
            expect(screen.getByText('5')).toBeInTheDocument();

            fireEvent.click(screen.getByText('Mídia, links e docs'));
            expect(setIsMediaModalOpen).toHaveBeenCalledWith(true);
        });

        it('opens NewTagModal when submitting an unknown tag', () => {
            render(<ChatContactSidebar {...defaultProps} tagSearchQuery="tag_nova" isTagDropdownOpen={true} />);
            const addBtn = screen.getByText('Adicionar');
            fireEvent.mouseDown(addBtn);
            expect(screen.getByText('Escolher Cor para Novo Marcador')).toBeInTheDocument();
            expect(screen.getAllByDisplayValue('tag_nova')).toHaveLength(2);
        });
    });

    describe('ContactProfileCard', () => {
        it('shows closed window badge when 24h window is closed', () => {
            render(
                <ContactProfileCard
                    selectedConvo={mockSelectedConvo}
                    setSelectedConvo={vi.fn()}
                    timeLeft24h="Janela Fechada"
                    handleClose24hWindow={vi.fn()}
                    getFirstName={(n) => n.split(' ')[0]}
                />
            );
            expect(screen.getByText(/Janela 24h: Janela Fechada/i)).toBeInTheDocument();
            expect(screen.queryByText(/Encerrar Janela 24h/i)).not.toBeInTheDocument();
        });

        it('triggers handleClose24hWindow on button click when window is open', () => {
            const handleClose = vi.fn();
            render(
                <ContactProfileCard
                    selectedConvo={mockSelectedConvo}
                    setSelectedConvo={vi.fn()}
                    timeLeft24h="10h restando"
                    handleClose24hWindow={handleClose}
                    getFirstName={(n) => n.split(' ')[0]}
                />
            );
            const closeBtn = screen.getByText(/Encerrar Janela 24h/i);
            fireEvent.click(closeBtn);
            expect(handleClose).toHaveBeenCalled();
        });
    });

    describe('ContactTagsSection', () => {
        it('renders tags and triggers remove tag', () => {
            const handleRemove = vi.fn();
            render(
                <ContactTagsSection
                    labels={['VIP', 'Lead']}
                    availableLabels={['VIP', 'Lead', 'Outro']}
                    getLabelColor={() => '#3B82F6'}
                    handleRemoveTag={handleRemove}
                    tagSearchQuery=""
                    setTagSearchQuery={vi.fn()}
                    isTagDropdownOpen={false}
                    setIsTagDropdownOpen={vi.fn()}
                    handleTagSubmit={vi.fn()}
                />
            );
            expect(screen.getByText(/VIP/)).toBeInTheDocument();
            const removeBtn = screen.getByLabelText('Remover tag VIP');
            fireEvent.click(removeBtn);
            expect(handleRemove).toHaveBeenCalledWith('VIP');
        });
    });

    describe('MaximizedNoteModal', () => {
        it('renders textarea and allows closing', () => {
            const onClose = vi.fn();
            render(
                <MaximizedNoteModal
                    isOpen={true}
                    onClose={onClose}
                    contactName="Maria Silva"
                    phone="5511999998888"
                    privateNote="Nota de teste"
                    setPrivateNote={vi.fn()}
                    isSavingNote={false}
                    handleSaveNote={vi.fn()}
                />
            );
            expect(screen.getByText(/Anotação Privada — Maria Silva/i)).toBeInTheDocument();
            const closeBtn = screen.getByTitle('Fechar modal');
            fireEvent.click(closeBtn);
            expect(onClose).toHaveBeenCalled();
        });
    });

    describe('NewTagModal', () => {
        it('renders color choices and triggers add tag with color', async () => {
            const handleAdd = vi.fn();
            const setModalData = vi.fn();
            render(
                <NewTagModal
                    newTagModalData={{ isOpen: true, name: 'NovaTag', color: '#EF4444' }}
                    setNewTagModalData={setModalData}
                    handleAddTagWithName={handleAdd}
                />
            );
            expect(screen.getByText('Escolher Cor para Novo Marcador')).toBeInTheDocument();
            const createBtn = screen.getByText('Criar e Aplicar Marcador');
            fireEvent.click(createBtn);
            expect(handleAdd).toHaveBeenCalledWith('NovaTag', '#EF4444');
        });
    });

    describe('ContactProfileCard Message Accounting', () => {
        it('renders message count sent by user and agent correctly', () => {
            render(
                <ContactProfileCard
                    selectedConvo={mockSelectedConvo}
                    setSelectedConvo={vi.fn()}
                    timeLeft24h="22h 10m"
                    handleClose24hWindow={vi.fn()}
                    getFirstName={(name) => name.split(' ')[0]}
                    onShareContact={vi.fn()}
                    userMessagesCount={45}
                    agentMessagesCount={32}
                    totalMessagesCount={77}
                />
            );

            expect(screen.getByText('45')).toBeInTheDocument();
            expect(screen.getByText('32')).toBeInTheDocument();
            expect(screen.getByText('77 total')).toBeInTheDocument();
            expect(screen.getByText('Usuário')).toBeInTheDocument();
            expect(screen.getByText('Agente')).toBeInTheDocument();
        });

        it('ChatContactSidebar calculates and passes message counts from mediaData or messages array', () => {
            const mockMessages = [
                { id: 1, sender_type: 'contact', content: 'Oi' },
                { id: 2, sender_type: 'contact', content: 'Tudo bem?' },
                { id: 3, sender_type: 'user', content: 'Olá! Como posso ajudar?' }
            ];

            render(
                <ChatContactSidebar
                    {...defaultProps}
                    messages={mockMessages}
                    mediaData={{ user_messages_count: 15, agent_messages_count: 20, total_messages: 35 }}
                />
            );

            expect(screen.getByText('15')).toBeInTheDocument();
            expect(screen.getByText('20')).toBeInTheDocument();
            expect(screen.getByText('35 total')).toBeInTheDocument();
        });

        it('renders mobile close button and calls onClose when clicked', () => {
            const handleClose = vi.fn();
            render(
                <ChatContactSidebar
                    {...defaultProps}
                    onClose={handleClose}
                />
            );

            const closeBtn = screen.getByTestId('contact-sidebar-close-btn');
            expect(closeBtn).toBeInTheDocument();
            fireEvent.click(closeBtn);
            expect(handleClose).toHaveBeenCalledTimes(1);
        });

        it('permite abrir o modo de edição do nome do contato, editar e cancelar', () => {
            render(<ChatContactSidebar {...defaultProps} />);

            const editBtn = screen.getByTestId('edit-contact-name-btn');
            expect(editBtn).toBeInTheDocument();
            fireEvent.click(editBtn);

            const input = screen.getByTestId('edit-contact-name-input');
            expect(input).toBeInTheDocument();
            expect(input.value).toBe('Maria Silva');

            fireEvent.change(input, { target: { value: 'Maria Silva VIP' } });
            expect(input.value).toBe('Maria Silva VIP');

            // Cancelar
            const cancelBtn = screen.getByTestId('cancel-contact-name-btn');
            fireEvent.click(cancelBtn);

            expect(screen.queryByTestId('edit-contact-name-input')).not.toBeInTheDocument();
            expect(screen.getByText('Maria Silva')).toBeInTheDocument();
        });

        it('salva o nome do contato chamando a API e atualizando os estados', async () => {
            const setSelectedConvo = vi.fn();
            const setConversations = vi.fn();
            fetchWithAuth.mockResolvedValueOnce({
                ok: true,
                json: async () => ({ status: 'ok', contact_name: 'Maria Silva VIP' })
            });

            const dispatchSpy = vi.spyOn(window, 'dispatchEvent');

            render(
                <ChatContactSidebar
                    {...defaultProps}
                    setSelectedConvo={setSelectedConvo}
                    setConversations={setConversations}
                />
            );

            // Clica no display do nome para iniciar edição
            const nameDisplay = screen.getByTestId('contact-name-display');
            fireEvent.click(nameDisplay);

            const input = screen.getByTestId('edit-contact-name-input');
            fireEvent.change(input, { target: { value: 'Maria Silva VIP' } });

            const saveBtn = screen.getByTestId('save-contact-name-btn');
            fireEvent.click(saveBtn);

            await vi.waitFor(() => {
                expect(fetchWithAuth).toHaveBeenCalledWith(
                    expect.stringContaining('/chat/conversations/123/contact-name'),
                    expect.objectContaining({
                        method: 'PATCH',
                        body: JSON.stringify({ contact_name: 'Maria Silva VIP' })
                    })
                );
                expect(setSelectedConvo).toHaveBeenCalled();
            });

            expect(setConversations).toHaveBeenCalled();
            expect(dispatchSpy).toHaveBeenCalledWith(
                expect.objectContaining({
                    type: 'contact-name-updated'
                })
            );
        });

        it('renderiza o botão Adicionar @instagram quando conversa não tem instagram', () => {
            render(<ChatContactSidebar {...defaultProps} selectedConvo={{ ...mockSelectedConvo, instagram: null }} />);
            const addInstaBtn = screen.getByTestId('add-contact-instagram-btn');
            expect(addInstaBtn).toBeInTheDocument();
            expect(screen.getByText('Adicionar @instagram')).toBeInTheDocument();

            fireEvent.click(addInstaBtn);
            const input = screen.getByTestId('edit-contact-instagram-input');
            expect(input).toBeInTheDocument();

            const cancelBtn = screen.getByTestId('cancel-contact-instagram-btn');
            fireEvent.click(cancelBtn);
            expect(screen.queryByTestId('edit-contact-instagram-input')).not.toBeInTheDocument();
        });

        it('renderiza o badge do instagram com link direto quando preenchido', () => {
            render(
                <ChatContactSidebar
                    {...defaultProps}
                    selectedConvo={{ ...mockSelectedConvo, instagram: 'maria_insta' }}
                />
            );
            const link = screen.getByTestId('contact-instagram-link');
            expect(link).toBeInTheDocument();
            expect(link).toHaveAttribute('href', 'https://instagram.com/maria_insta');
            expect(screen.getByText('@maria_insta')).toBeInTheDocument();

            const editBtn = screen.getByTestId('edit-contact-instagram-btn');
            expect(editBtn).toBeInTheDocument();
        });

        it('salva o instagram do contato chamando a API PATCH e emitindo evento', async () => {
            const setSelectedConvo = vi.fn();
            const setConversations = vi.fn();
            fetchWithAuth.mockResolvedValueOnce({
                ok: true,
                json: async () => ({ status: 'ok', instagram: 'maria_insta_oficial' })
            });

            const dispatchSpy = vi.spyOn(window, 'dispatchEvent');

            render(
                <ChatContactSidebar
                    {...defaultProps}
                    selectedConvo={{ ...mockSelectedConvo, instagram: null }}
                    setSelectedConvo={setSelectedConvo}
                    setConversations={setConversations}
                />
            );

            const addInstaBtn = screen.getByTestId('add-contact-instagram-btn');
            fireEvent.click(addInstaBtn);

            const input = screen.getByTestId('edit-contact-instagram-input');
            fireEvent.change(input, { target: { value: '@maria_insta_oficial' } });

            const saveBtn = screen.getByTestId('save-contact-instagram-btn');
            fireEvent.click(saveBtn);

            await vi.waitFor(() => {
                expect(fetchWithAuth).toHaveBeenCalledWith(
                    expect.stringContaining('/chat/conversations/123/instagram'),
                    expect.objectContaining({
                        method: 'PATCH',
                        body: JSON.stringify({ instagram: '@maria_insta_oficial' })
                    }),
                    undefined
                );
                expect(setSelectedConvo).toHaveBeenCalled();
            });

            expect(setConversations).toHaveBeenCalled();
            expect(dispatchSpy).toHaveBeenCalledWith(
                expect.objectContaining({
                    type: 'contact-instagram-updated'
                })
            );
        });

        it('renderiza o botão de Disparar Template no perfil do contato e aciona o callback', () => {
            const onOpenSendTemplate = vi.fn();
            render(<ChatContactSidebar {...defaultProps} onOpenSendTemplate={onOpenSendTemplate} />);
            const btn = screen.getByTestId('contact-profile-send-template-btn');
            expect(btn).toBeInTheDocument();
            expect(screen.getByText('Template')).toBeInTheDocument();
            fireEvent.click(btn);
            expect(onOpenSendTemplate).toHaveBeenCalledTimes(1);
        });
    });

    describe('Edição inline de E-mail do Contato', () => {
        it('renderiza o botão Adicionar e-mail quando conversa não tem e-mail', () => {
            render(<ChatContactSidebar {...defaultProps} selectedConvo={{ ...mockSelectedConvo, email: null }} />);
            const addEmailBtn = screen.getByTestId('add-contact-email-btn');
            expect(addEmailBtn).toBeInTheDocument();
            expect(screen.getByText('Adicionar e-mail')).toBeInTheDocument();

            fireEvent.click(addEmailBtn);
            expect(screen.getByTestId('edit-contact-email-input')).toBeInTheDocument();

            fireEvent.click(screen.getByTestId('cancel-contact-email-btn'));
            expect(screen.queryByTestId('edit-contact-email-input')).not.toBeInTheDocument();
        });

        it('renderiza o badge do e-mail quando preenchido', () => {
            render(
                <ChatContactSidebar
                    {...defaultProps}
                    selectedConvo={{ ...mockSelectedConvo, email: 'maria@empresa.com' }}
                />
            );
            expect(screen.getByTestId('contact-email-display')).toHaveTextContent('maria@empresa.com');
            expect(screen.getByTestId('copy-contact-email-btn')).toBeInTheDocument();
            expect(screen.getByTestId('edit-contact-email-btn')).toBeInTheDocument();
        });

        it('salva o e-mail do contato chamando a API PATCH e emitindo evento', async () => {
            const setSelectedConvo = vi.fn();
            const setConversations = vi.fn();
            fetchWithAuth.mockResolvedValueOnce({
                ok: true,
                json: async () => ({ status: 'ok', email: 'maria.nova@empresa.com' })
            });

            const dispatchSpy = vi.spyOn(window, 'dispatchEvent');

            render(
                <ChatContactSidebar
                    {...defaultProps}
                    selectedConvo={{ ...mockSelectedConvo, email: null }}
                    setSelectedConvo={setSelectedConvo}
                    setConversations={setConversations}
                />
            );

            fireEvent.click(screen.getByTestId('add-contact-email-btn'));
            fireEvent.change(screen.getByTestId('edit-contact-email-input'), {
                target: { value: 'maria.nova@empresa.com' }
            });
            fireEvent.click(screen.getByTestId('save-contact-email-btn'));

            await vi.waitFor(() => {
                expect(fetchWithAuth).toHaveBeenCalledWith(
                    expect.stringContaining('/chat/conversations/123/email'),
                    expect.objectContaining({
                        method: 'PATCH',
                        body: JSON.stringify({ email: 'maria.nova@empresa.com' })
                    }),
                    undefined
                );
                expect(setSelectedConvo).toHaveBeenCalled();
            });

            expect(setConversations).toHaveBeenCalled();
            expect(dispatchSpy).toHaveBeenCalledWith(
                expect.objectContaining({
                    type: 'contact-email-updated'
                })
            );
        });
    });
});

