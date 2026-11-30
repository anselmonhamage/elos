/**
 * Notificações In-App e Aprovação de Pedidos de Seguimento:
 * - GET /api/notifications
 * - POST /api/notifications/read
 * - POST /api/social/requests/<id>/accept | /reject
 */

import { t } from './i18n.js';
import { renderIcon } from './icons.js';
import { respondFollowRequest } from './social.js';
import { apiFetch, escapeHtml, safeUrl, showToast } from './utils.js';

function updateUnreadBadge(total) {
    const badge = document.getElementById('notif-unread-badge');
    if (!badge) return;
    const count = Math.max(0, Number(total || 0));
    badge.textContent = String(count);
    badge.classList.toggle('hidden', count === 0);
}

export function initNotifications() {
    const modal = document.getElementById('notifications-modal');
    const pendingSection = document.getElementById('pending-requests-section');
    const pendingList = document.getElementById('pending-requests-list');
    const notifList = document.getElementById('notifications-list');
    const markAllBtn = document.getElementById('mark-all-notifs-read-btn');

    if (!modal || !notifList) return;

    async function loadNotifications() {
        notifList.innerHTML = '<p class="form-help">Carregando notificações...</p>';
        try {
            const data = await apiFetch('/api/notifications');
            const notifications = data.notifications || data.items || [];
            const pendingRequests = data.pending_requests || data.follow_requests || [];
            const unreadCount =
                data.unread_count !== undefined
                    ? Number(data.unread_count)
                    : notifications.filter((n) => !n.is_read).length;

            updateUnreadBadge(unreadCount + pendingRequests.length);

            if (pendingSection && pendingList) {
                if (pendingRequests.length) {
                    pendingSection.classList.remove('hidden');
                    pendingList.innerHTML = pendingRequests
                        .map((req) => {
                            const reqId = Number(req.id || req.follow_id);
                            const name = req.follower_name || req.name || t('js.default_member', 'Membro');
                            const username = req.follower_username || req.username || '';
                            const initials = req.follower_initials || req.initials || 'EL';
                            const avatar = req.follower_avatar || req.profile_image;
                            const avatarHtml = avatar
                                ? `<img src="${escapeHtml(safeUrl(avatar))}" alt="${escapeHtml(name)}" class="avatar-circle">`
                                : `<span class="avatar-circle">${escapeHtml(initials)}</span>`;

                            return `
                                <div class="notif-item unread" data-follow-request-id="${reqId}">
                                    <div class="notif-item-left">
                                        ${avatarHtml}
                                        <div>
                                            <div class="notif-title">${escapeHtml(name)}</div>
                                            <div class="notif-msg font-code">@${escapeHtml(username)} pediu para seguir você</div>
                                        </div>
                                    </div>
                                    <div class="notif-actions">
                                        <button type="button" class="btn btn-primary btn-xs btn-req-accept" data-request-id="${reqId}">Aceitar</button>
                                        <button type="button" class="btn btn-outline btn-xs btn-req-reject" data-request-id="${reqId}">Recusar</button>
                                    </div>
                                </div>`;
                        })
                        .join('');
                } else {
                    pendingSection.classList.add('hidden');
                    pendingList.innerHTML = '';
                }
            }

            if (!notifications.length) {
                notifList.innerHTML = '<p class="form-help">Nenhuma notificação recente por aqui.</p>';
                return;
            }

            notifList.innerHTML = notifications
                .map((n) => {
                    const avatarHtml = n.actor_avatar
                        ? `<img src="${escapeHtml(safeUrl(n.actor_avatar))}" alt="${escapeHtml(n.actor_name)}" class="avatar-circle">`
                        : `<span class="avatar-circle">${escapeHtml(n.actor_initials || 'EL')}</span>`;
                    const targetLink = safeUrl(n.link_url || '/');

                    return `
                        <div class="notif-item ${n.is_read ? '' : 'unread'}" data-notif-id="${Number(n.id)}">
                            <a href="${escapeHtml(targetLink)}" class="notif-item-left notif-link-item" data-notif-id="${Number(n.id)}">
                                ${avatarHtml}
                                <div>
                                    <div class="notif-title">${escapeHtml(n.title || 'Notificação')}</div>
                                    <div class="notif-msg">${escapeHtml(n.message || '')}</div>
                                    <div class="notif-time">${escapeHtml(n.created_at || '')}</div>
                                </div>
                            </a>
                            ${
                                !n.is_read
                                    ? `<button type="button" class="btn btn-xs btn-ghost btn-mark-one-read" data-notif-id="${Number(n.id)}" title="${escapeHtml(t('js.mark_read', 'Marcar como lida'))}" aria-label="${escapeHtml(t('js.mark_read', 'Marcar como lida'))}">${renderIcon('check', 13)}</button>`
                                    : ''
                            }
                        </div>`;
                })
                .join('');
        } catch (err) {
            notifList.innerHTML = `<p class="form-help" style="color:var(--danger);">${escapeHtml(err.message || 'Erro ao carregar notificações.')}</p>`;
        }
    }

    modal.addEventListener('elos:modal-open', () => {
        loadNotifications();
    });

    if (markAllBtn) {
        markAllBtn.addEventListener('click', async () => {
            try {
                await apiFetch('/api/notifications/read', {
                    method: 'POST',
                    json: {}
                });
                notifList.querySelectorAll('.notif-item.unread').forEach((el) => el.classList.remove('unread'));
                notifList.querySelectorAll('.btn-mark-one-read').forEach((btn) => btn.remove());
                const remainingReqs = pendingList ? pendingList.querySelectorAll('[data-follow-request-id]').length : 0;
                updateUnreadBadge(remainingReqs);
                showToast('Todas as notificações marcadas como lidas!', 'success');
            } catch (err) {
                showToast(err.message || 'Erro ao marcar notificações.', 'error');
            }
        });
    }

    modal.addEventListener('click', async (e) => {
        const acceptBtn = e.target.closest('.btn-req-accept');
        const rejectBtn = e.target.closest('.btn-req-reject');
        if (acceptBtn || rejectBtn) {
            const btn = acceptBtn || rejectBtn;
            const reqId = btn.getAttribute('data-request-id');
            if (!reqId) return;

            btn.disabled = true;
            try {
                const data = await respondFollowRequest(reqId, Boolean(acceptBtn));
                showToast(data.message || (acceptBtn ? 'Pedido aceito!' : 'Pedido recusado.'), 'success');
                btn.closest('[data-follow-request-id]')?.remove();
                if (pendingList && !pendingList.querySelector('[data-follow-request-id]')) {
                    pendingSection?.classList.add('hidden');
                }
                const unreadNotifs = notifList.querySelectorAll('.notif-item.unread').length;
                const remainingReqs = pendingList ? pendingList.querySelectorAll('[data-follow-request-id]').length : 0;
                updateUnreadBadge(unreadNotifs + remainingReqs);
            } catch (err) {
                showToast(err.message || 'Erro ao responder pedido.', 'error');
                btn.disabled = false;
            }
            return;
        }

        const markOneBtn = e.target.closest('.btn-mark-one-read');
        if (markOneBtn) {
            const notifId = Number(markOneBtn.getAttribute('data-notif-id'));
            if (!notifId) return;
            try {
                await apiFetch('/api/notifications/read', {
                    method: 'POST',
                    json: { notification_id: notifId }
                });
                markOneBtn.closest('.notif-item')?.classList.remove('unread');
                markOneBtn.remove();
                const unreadNotifs = notifList.querySelectorAll('.notif-item.unread').length;
                const remainingReqs = pendingList ? pendingList.querySelectorAll('[data-follow-request-id]').length : 0;
                updateUnreadBadge(unreadNotifs + remainingReqs);
            } catch {
                // Silencioso
            }
            return;
        }

        const notifLink = e.target.closest('.notif-link-item');
        if (notifLink) {
            const notifId = Number(notifLink.getAttribute('data-notif-id'));
            if (notifId) {
                apiFetch('/api/notifications/read', {
                    method: 'POST',
                    json: { notification_id: notifId }
                }).catch(() => {});
            }
        }
    });
}
