/**
 * Gerenciador unificado de Modais do Elos (abertura, fecho, Escape, abas internas e lazy-load).
 */

function syncBodyModalLock() {
    const anyOpen = document.querySelector('.modal-overlay.open') !== null;
    document.body.classList.toggle('modal-open', anyOpen);
}

export function openModalById(modalId) {
    const modal = document.getElementById(modalId);
    if (!modal) return;

    // Fecha dropdown "+ Criar" se estiver aberto
    const createDropdown = document.getElementById('create-menu-dropdown');
    if (createDropdown) createDropdown.classList.add('hidden');

    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    syncBodyModalLock();

    // Dispara evento customizado para lazy-loading (ex: admin metrics/users, notifications)
    modal.dispatchEvent(new CustomEvent('elos:modal-open', { bubbles: true, detail: { modalId } }));
}

export function closeModal(modal) {
    if (!modal) return;
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
    syncBodyModalLock();
}

export function closeAllModals() {
    document.querySelectorAll('.modal-overlay.open').forEach((m) => closeModal(m));
}

export function initModals() {
    const triggerMap = [
        ['open-login-btn', 'login-modal'],
        ['open-register-btn', 'register-modal'],
        ['open-profile-btn', 'profile-modal'],
        ['open-create-space-btn', 'create-space-modal'],
        ['open-create-post-btn', 'create-post-modal'],
        ['open-notifications-btn', 'notifications-modal'],
        ['open-admin-btn', 'admin-modal'],
        ['open-edit-welcome-btn', 'edit-welcome-modal'],
        ['open-empty-upload-btn', 'edit-welcome-modal'],
        ['open-edit-special-btn', 'edit-special-modal'],
        ['open-space-settings-btn', 'space-settings-modal'],
        ['open-terminal-cmds-btn', 'space-terminal-cmds-modal'],
        ['open-terms-btn', 'terms-modal'],
        ['open-privacy-btn', 'privacy-modal'],
        ['open-support-btn', 'support-modal'],
        ['open-faq-btn', 'faq-modal']
    ];

    triggerMap.forEach(([btnId, modalId]) => {
        const btn = document.getElementById(btnId);
        if (btn) {
            btn.addEventListener('click', () => openModalById(modalId));
        }
    });

    // Generic delegated triggers: data-open-modal & data-close-modal
    document.addEventListener('click', (e) => {
        const openTrigger = e.target.closest('[data-open-modal]');
        if (openTrigger) {
            const targetId = openTrigger.getAttribute('data-open-modal');
            if (targetId) openModalById(targetId);
            return;
        }

        const closeTrigger = e.target.closest('[data-close-modal]');
        if (closeTrigger) {
            closeModal(closeTrigger.closest('.modal-overlay'));
            return;
        }

        if (e.target.classList && e.target.classList.contains('modal-overlay')) {
            closeModal(e.target);
        }
    });

    // Switch between Login & Register
    const switchToRegister = document.getElementById('switch-to-register');
    const switchToLogin = document.getElementById('switch-to-login');
    if (switchToRegister) {
        switchToRegister.addEventListener('click', () => {
            closeModal(document.getElementById('login-modal'));
            openModalById('register-modal');
        });
    }
    if (switchToLogin) {
        switchToLogin.addEventListener('click', () => {
            closeModal(document.getElementById('register-modal'));
            openModalById('login-modal');
        });
    }

    // Internal Modal Tabs (ex: Profile modal Dados / Segurança)
    document.querySelectorAll('[data-modal-tab]').forEach((tabBtn) => {
        tabBtn.addEventListener('click', () => {
            const targetPaneId = tabBtn.getAttribute('data-modal-tab');
            const modal = tabBtn.closest('.modal-card');
            if (!modal || !targetPaneId) return;

            modal.querySelectorAll('[data-modal-tab]').forEach((b) => {
                b.classList.toggle('active', b === tabBtn);
            });
            modal.querySelectorAll('.modal-tab-pane').forEach((pane) => {
                pane.classList.toggle('hidden', pane.id !== targetPaneId);
            });
        });
    });

    // Escape closes open modals & image zoom overlay
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const preview = document.getElementById('image-preview-overlay');
            if (preview && !preview.classList.contains('hidden')) {
                preview.classList.add('hidden');
                preview.setAttribute('aria-hidden', 'true');
                return;
            }
            closeAllModals();
        }
    });
}
