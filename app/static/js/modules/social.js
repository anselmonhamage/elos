/**
 * Grafo Social do Elos:
 * - Botão interativo Seguir / Seguindo / Solicitado (.btn-follow-toggle)
 * - Modal de Seguidores & Seguindo (GET /api/social/users/<username>/followers|following)
 * - Aceitar / Recusar pedidos de seguimento (/api/social/requests/<id>/accept|reject)
 */

import { t } from './i18n.js';
import { renderIcon } from './icons.js';
import { openModalById } from './modals.js';
import { apiFetch, escapeHtml, safeUrl, showToast } from './utils.js';

function normalizeStatus(status) {
    if (status === 'accepted' || status === 'following') return 'following';
    if (status === 'pending') return 'pending';
    return 'none';
}

function applyFollowButtonState(btn, status) {
    const normalized = normalizeStatus(status);
    btn.setAttribute('data-status', normalized);
    btn.classList.remove('btn-follow', 'btn-following', 'btn-pending');

    if (normalized === 'following') {
        btn.classList.add('btn-following');
        btn.innerHTML = `${renderIcon('user-check', 14)}<span>${escapeHtml(t('js.following', 'Seguindo'))}</span>`;
    } else if (normalized === 'pending') {
        btn.classList.add('btn-pending');
        btn.innerHTML = `${renderIcon('clock', 14)}<span>${escapeHtml(t('js.requested', 'Solicitado'))}</span>`;
    } else {
        btn.classList.add('btn-follow');
        btn.innerHTML = `${renderIcon('user-plus', 14)}<span>${escapeHtml(t('js.follow', 'Seguir'))}</span>`;
    }
}

export async function respondFollowRequest(requestId, accept) {
    const action = accept ? 'accept' : 'reject';
    return apiFetch(`/api/social/requests/${encodeURIComponent(requestId)}/${action}`, {
        method: 'POST',
        json: {}
    });
}

export function initSocial() {
    // 1. Follow / Unfollow Toggle
    document.addEventListener('click', async (e) => {
        const btn = e.target.closest('.btn-follow-toggle');
        if (!btn) return;

        const username = btn.getAttribute('data-username');
        if (!username) return;

        const currentStatus = normalizeStatus(btn.getAttribute('data-status') || 'none');
        const counterId = btn.getAttribute('data-followers-counter');
        const reloadOnFollow = btn.getAttribute('data-reload-on-follow') === 'true';

        btn.disabled = true;
        try {
            let data;
            if (currentStatus === 'none') {
                data = await apiFetch(`/api/social/follow/${encodeURIComponent(username)}`, {
                    method: 'POST',
                    json: {}
                });
                const nextStatus = normalizeStatus(data.status || 'following');
                document
                    .querySelectorAll(`.btn-follow-toggle[data-username="${CSS.escape(username)}"]`)
                    .forEach((b) => applyFollowButtonState(b, nextStatus));

                if (counterId && nextStatus === 'following') {
                    const counterEl = document.getElementById(counterId);
                    if (counterEl) {
                        const nextCount =
                            data.followers_count !== undefined
                                ? Number(data.followers_count)
                                : Number(counterEl.textContent || 0) + 1;
                        counterEl.textContent = String(nextCount);
                    }
                }
                showToast(data.message || (nextStatus === 'pending' ? 'Pedido enviado!' : `Agora você segue @${username}!`), 'success');

                if (reloadOnFollow && nextStatus === 'following') {
                    setTimeout(() => window.location.reload(), 550);
                }
            } else {
                try {
                    data = await apiFetch(`/api/social/unfollow/${encodeURIComponent(username)}`, {
                        method: 'POST',
                        json: {}
                    });
                } catch (err) {
                    if (err.status === 404 || err.status === 405) {
                        data = await apiFetch(`/api/social/follow/${encodeURIComponent(username)}`, {
                            method: 'DELETE'
                        });
                    } else {
                        throw err;
                    }
                }

                document
                    .querySelectorAll(`.btn-follow-toggle[data-username="${CSS.escape(username)}"]`)
                    .forEach((b) => applyFollowButtonState(b, 'none'));

                if (counterId && currentStatus === 'following') {
                    const counterEl = document.getElementById(counterId);
                    if (counterEl) {
                        const nextCount =
                            data.followers_count !== undefined
                                ? Number(data.followers_count)
                                : Math.max(0, Number(counterEl.textContent || 0) - 1);
                        counterEl.textContent = String(nextCount);
                    }
                }
                showToast(data.message || `Deixou de seguir @${username}.`);
            }
        } catch (err) {
            showToast(err.message || 'Erro ao atualizar seguimento.', 'error');
        } finally {
            btn.disabled = false;
        }
    });

    // 2. Followers / Following Modal Loader
    document.addEventListener('click', async (e) => {
        const trigger = e.target.closest('.btn-open-social-list');
        if (!trigger) return;

        const username = trigger.getAttribute('data-username');
        const listType = trigger.getAttribute('data-list-type') || 'followers';
        const titleEl = document.getElementById('social-list-modal-title');
        const bodyEl = document.getElementById('social-list-modal-body');

        if (!username || !bodyEl) return;

        if (titleEl) {
            titleEl.textContent = listType === 'following' ? `Seguindo (@${username})` : `Seguidores de @${username}`;
        }
        bodyEl.innerHTML = '<p class="form-help">Carregando lista...</p>';
        openModalById('social-list-modal');

        try {
            const data = await apiFetch(`/api/social/users/${encodeURIComponent(username)}/${encodeURIComponent(listType)}`);
            const users = data.users || data.items || [];

            if (!users.length) {
                bodyEl.innerHTML = `<p class="form-help">${escapeHtml(t('js.social_empty', 'Nenhuma pessoa encontrada nesta lista ainda.'))}</p>`;
                return;
            }

            const currentUsername = document.body.dataset.currentUsername || '';
            const isAuth = document.body.dataset.authenticated === 'true';

            bodyEl.innerHTML = users
                .map((u) => {
                    const avatarHtml = u.profile_image
                        ? `<img src="${escapeHtml(safeUrl(u.profile_image))}" alt="${escapeHtml(u.name)}" class="avatar-circle">`
                        : `<span class="avatar-circle">${escapeHtml(u.initials || 'EL')}</span>`;

                    let actionHtml = '';
                    if (isAuth && u.username && u.username !== currentUsername && u.relationship_status !== 'self') {
                        const st = normalizeStatus(u.relationship_status || 'none');
                        const cls = st === 'following' ? 'btn-following' : st === 'pending' ? 'btn-pending' : 'btn-follow';
                        const lbl = st === 'following'
                            ? t('js.following', 'Seguindo')
                            : st === 'pending'
                                ? t('js.requested', 'Solicitado')
                                : t('js.follow', 'Seguir');
                        const iconName = st === 'following' ? 'user-check' : st === 'pending' ? 'clock' : 'user-plus';
                        actionHtml = `<button type="button" class="btn-follow-toggle ${cls}" data-username="${escapeHtml(u.username)}" data-status="${st}">${renderIcon(iconName, 13)}<span>${escapeHtml(lbl)}</span></button>`;
                    }

                    return `
                        <div class="sidebar-dev-item" style="padding:8px 0;border-bottom:1px solid var(--border-light);">
                            <a href="/@${encodeURIComponent(u.username || '')}" class="sidebar-dev-info">
                                ${avatarHtml}
                                <div class="sidebar-dev-text">
                                    <span class="sidebar-dev-name">${escapeHtml(u.name || t('js.default_member', 'Membro'))}</span>
                                    <span class="sidebar-dev-sub font-code">@${escapeHtml(u.username || '')}${u.headline ? ' · ' + escapeHtml(u.headline) : ''}</span>
                                </div>
                            </a>
                            ${actionHtml}
                        </div>`;
                })
                .join('');
        } catch (err) {
            bodyEl.innerHTML = `<p class="form-help" style="color:var(--danger);">${escapeHtml(err.message || 'Erro ao carregar lista.')}</p>`;
        }
    });
}
