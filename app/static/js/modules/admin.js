/**
 * Painel Administrativo do Elos:
 * - Métricas KPI (GET /admin/api/metrics)
 * - Listagem e busca de utilizadores (GET /admin/users)
 * - Alternar papel Escritor (POST /admin/toggle-role/<id>)
 * - Suspender / Reativar conta (POST /admin/toggle-active/<id>)
 */

import { apiFetch, escapeHtml, safeUrl, showToast } from './utils.js';

export function initAdmin() {
    const adminModal = document.getElementById('admin-modal');
    const usersTbody = document.getElementById('admin-users-tbody');
    const userSearchInput = document.getElementById('admin-user-search');

    if (!adminModal) return;

    async function loadMetrics() {
        try {
            const data = await apiFetch('/admin/api/metrics');
            const m = data.metrics || data;
            const setKpi = (id, val) => {
                const el = document.getElementById(id);
                if (el && val !== undefined) el.textContent = String(val);
            };
            setKpi('kpi-users', m.total_users);
            setKpi('kpi-spaces', m.total_spaces);
            setKpi('kpi-wishes', m.total_wishes);
            setKpi('kpi-posts', m.total_posts);
            setKpi('kpi-follows', m.total_follows);
        } catch (err) {
            showToast(err.message || 'Erro ao carregar métricas administrativas.', 'error');
        }
    }

    async function loadUsers(search = '') {
        if (!usersTbody) return;
        usersTbody.innerHTML = '<p class="form-help" style="text-align:center;padding:12px 0;">Carregando membros...</p>';

        try {
            const qs = search ? `?q=${encodeURIComponent(search)}` : '';
            const data = await apiFetch(`/admin/users${qs}`);
            const users = data.users || [];

            if (!users.length) {
                usersTbody.innerHTML = '<p class="form-help" style="text-align:center;padding:12px 0;">Nenhum membro encontrado.</p>';
                return;
            }

            const currentUserId = Number(document.body.dataset.currentUserId || 0);

            usersTbody.innerHTML = users
                .map((u) => {
                    const roleBadge = u.is_admin
                        ? '<span class="role-pill role-admin">Admin</span>'
                        : u.is_writer
                            ? '<span class="role-pill role-writer">Escritor</span>'
                            : '<span class="role-pill role-user">Membro</span>';

                    const isActive = u.is_active_account !== false;
                    const statusBadge = isActive
                        ? '<span class="pill-badge pill-occasion-milestone">Ativo</span>'
                        : '<span class="pill-badge pill-vis-private">Suspenso</span>';

                    const avatarHtml = u.profile_image
                        ? `<img src="${escapeHtml(safeUrl(u.profile_image))}" alt="${escapeHtml(u.name || '')}" class="avatar-circle admin-member-avatar">`
                        : `<span class="avatar-circle admin-member-avatar">${escapeHtml(u.initials || 'EL')}</span>`;

                    const writerBtn = !u.is_admin
                        ? `<button type="button" class="btn btn-xs btn-outline btn-admin-toggle-role" data-user-id="${Number(u.id)}">${u.is_writer ? 'Remover Escritor' : 'Tornar Escritor'}</button>`
                        : '';

                    const activeBtn =
                        !u.is_admin && Number(u.id) !== currentUserId
                            ? `<button type="button" class="btn btn-xs ${isActive ? 'btn-danger-outline' : 'btn-outline-pink'} btn-admin-toggle-active" data-user-id="${Number(u.id)}">${isActive ? 'Suspender' : 'Reativar'}</button>`
                            : '';

                    const actionsHtml = (writerBtn || activeBtn)
                        ? `<div class="admin-member-actions">${writerBtn}${activeBtn}</div>`
                        : '';

                    return `
                        <div class="admin-member-card" role="listitem" data-user-row="${Number(u.id)}">
                            <div class="admin-member-main">
                                ${avatarHtml}
                                <div class="admin-member-info">
                                    <div class="admin-member-top">
                                        <span class="admin-member-name">${escapeHtml(u.name || '')}</span>
                                        <a href="/@${encodeURIComponent(u.username || '')}" class="handle-link">@${escapeHtml(u.username || '')}</a>
                                        ${roleBadge}
                                        ${statusBadge}
                                    </div>
                                    <span class="admin-member-email">${escapeHtml(u.email || '')}</span>
                                </div>
                            </div>
                            ${actionsHtml}
                        </div>`;
                })
                .join('');
        } catch (err) {
            usersTbody.innerHTML = `<p class="form-help" style="text-align:center;color:var(--danger);padding:12px 0;">${escapeHtml(err.message || 'Erro ao carregar utilizadores.')}</p>`;
        }
    }

    adminModal.addEventListener('elos:modal-open', () => {
        loadMetrics();
        loadUsers(userSearchInput ? userSearchInput.value.trim() : '');
    });

    if (userSearchInput) {
        let searchTimer = null;
        userSearchInput.addEventListener('input', () => {
            if (searchTimer) clearTimeout(searchTimer);
            searchTimer = setTimeout(() => {
                loadUsers(userSearchInput.value.trim());
            }, 250);
        });
    }

    if (usersTbody) {
        usersTbody.addEventListener('click', async (e) => {
            const roleBtn = e.target.closest('.btn-admin-toggle-role');
            if (roleBtn) {
                const uid = roleBtn.getAttribute('data-user-id');
                if (!uid) return;
                roleBtn.disabled = true;
                try {
                    const data = await apiFetch(`/admin/toggle-role/${encodeURIComponent(uid)}`, {
                        method: 'POST',
                        json: {}
                    });
                    if (data.success) {
                        showToast(data.message || 'Papel atualizado!', 'success');
                        loadUsers(userSearchInput ? userSearchInput.value.trim() : '');
                    } else {
                        showToast(data.error || 'Erro ao alterar papel.', 'error');
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao alterar papel.', 'error');
                } finally {
                    roleBtn.disabled = false;
                }
                return;
            }

            const activeBtn = e.target.closest('.btn-admin-toggle-active');
            if (activeBtn) {
                const uid = activeBtn.getAttribute('data-user-id');
                if (!uid) return;
                activeBtn.disabled = true;
                try {
                    const data = await apiFetch(`/admin/toggle-active/${encodeURIComponent(uid)}`, {
                        method: 'POST',
                        json: {}
                    });
                    if (data.success) {
                        showToast(data.message || 'Estado da conta atualizado!', 'success');
                        loadUsers(userSearchInput ? userSearchInput.value.trim() : '');
                        loadMetrics();
                    } else {
                        showToast(data.error || 'Erro ao alterar estado da conta.', 'error');
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao alterar estado da conta.', 'error');
                } finally {
                    activeBtn.disabled = false;
                }
            }
        });
    }
}
