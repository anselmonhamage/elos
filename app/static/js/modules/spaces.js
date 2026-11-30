/**
 * Gestão completa de Espaços de Celebração, Galeria, Mensagem Especial,
 * Configurações, Link de Convite, Comandos de Terminal e Mural de Felicitações.
 */

import { updateMuralCarouselCounter, updateWelcomeCarouselCounter } from './carousels.js';
import { t } from './i18n.js';
import { renderIcon } from './icons.js';
import { closeModal } from './modals.js';
import { triggerConfetti } from './sound.js';
import { apiFetch, copyToClipboard, escapeHtml, resolveMediaUrl, safeUrl, showToast } from './utils.js';

const WISH_REACTION_META = [
    ['heart', 'heart', 'Carinho'],
    ['party', 'party', 'Festa'],
    ['rocket', 'rocket', 'Foguete'],
    ['fire', 'fire', 'Brabo'],
    ['code', 'code', 'Dev']
];

function renderWishCardHtml(wish, canEdit, currentUserId) {
    const avatarHtml = wish.author_avatar
        ? `<img src="${escapeHtml(safeUrl(wish.author_avatar))}" alt="${escapeHtml(wish.author)}" class="avatar-circle">`
        : `<span class="avatar-circle">${escapeHtml(wish.author_initials || 'EL')}</span>`;

    const handleHtml = wish.author_username
        ? `<a href="/@${encodeURIComponent(wish.author_username)}" class="handle-link">@${escapeHtml(wish.author_username)}</a>`
        : '';

    const pinBadgeHtml = wish.is_pinned ? `<span class="wish-pin-badge">${renderIcon('pin', 12)} ${escapeHtml(t('js.wish_pinned', 'Fixado'))}</span>` : '';

    const pinBtnHtml = canEdit
        ? `<button type="button" class="btn btn-xs btn-outline btn-pin-wish" data-wish-id="${Number(wish.id)}">${renderIcon(wish.is_pinned ? 'pin-off' : 'pin', 12)} ${escapeHtml(wish.is_pinned ? t('js.wish_unpin', 'Desafixar') : t('js.wish_pin', 'Fixar'))}</button>`
        : '';

    const canDelete = canEdit || (currentUserId && Number(wish.user_id) === Number(currentUserId));
    const deleteBtnHtml = canDelete
        ? `<button type="button" class="btn btn-xs btn-danger-outline btn-delete-wish" data-wish-id="${Number(wish.id)}">${renderIcon('trash', 12)} ${escapeHtml(t('js.wish_delete', 'Apagar'))}</button>`
        : '';

    const codeHtml = wish.code_snippet
        ? `
            <div class="code-snippet-block">
                <div class="code-snippet-header">
                    <span class="code-lang-pill">snippet</span>
                    <button type="button" class="btn-copy-code">${renderIcon('copy', 12)} ${escapeHtml(t('js.copy_code', 'Copiar Código'))}</button>
                </div>
                <pre class="code-snippet-pre"><code>${escapeHtml(wish.code_snippet)}</code></pre>
            </div>`
        : '';

    const counts = wish.reaction_counts || {};
    const reactionsHtml = WISH_REACTION_META.map(([key, iconName, label]) => {
        const activeClass = wish.my_reaction === key ? 'active' : '';
        const count = Number(counts[key] || 0);
        return `
            <button type="button" class="reaction-pill btn-wish-react ${activeClass}" data-wish-id="${Number(wish.id)}" data-reaction="${key}" title="${label}">
                ${renderIcon(iconName, 14)}
                <span class="reaction-count">${count}</span>
            </button>`;
    }).join('');

    const isAuth = document.body.dataset.authenticated === 'true';
    const replyFormHtml = isAuth
        ? `
            <form class="wish-reply-form comment-form-row" data-wish-id="${Number(wish.id)}">
                <input type="text" name="content" class="form-control" placeholder="Responder ou agradecer esta felicitação..." maxlength="1000" required>
                <button type="submit" class="btn btn-primary btn-sm">Enviar</button>
            </form>`
        : '';

    return `
        <div class="wish-scroll-card ${wish.is_pinned ? 'is-pinned' : ''}" data-wish-id="${Number(wish.id)}">
            <div class="wish-item-header">
                <div class="wish-author-wrap">
                    ${avatarHtml}
                    <div>
                        <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
                            <strong>${escapeHtml(wish.author)}</strong>
                            ${handleHtml}
                            ${pinBadgeHtml}
                        </div>
                        <div class="wish-role">${escapeHtml(wish.role || 'Comunidade Dev')} &middot; <span class="wish-time">${escapeHtml(wish.timestamp || 'Agora')}</span></div>
                    </div>
                </div>
                <div class="table-actions-group">
                    ${pinBtnHtml}
                    ${deleteBtnHtml}
                </div>
            </div>
            <p class="wish-text">${escapeHtml(wish.message)}</p>
            ${codeHtml}
            <div class="wish-footer-bar">
                <div class="reactions-bar" data-wish-reactions="${Number(wish.id)}">
                    ${reactionsHtml}
                </div>
                <button type="button" class="post-util-btn btn-toggle-wish-replies" data-wish-id="${Number(wish.id)}">
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/></svg>
                    <span>Respostas (<span id="wish-replies-count-${Number(wish.id)}">${Number(wish.replies_count || 0)}</span>)</span>
                </button>
            </div>
            <div id="wish-replies-${Number(wish.id)}" class="wish-replies-drawer hidden">
                <div class="post-comments-list" id="wish-replies-list-${Number(wish.id)}"></div>
                ${replyFormHtml}
            </div>
        </div>`;
}

function syncWelcomeGalleryUI(images, imageFit = 'contain') {
    const track = document.getElementById('welcome-carousel-track');
    const emptyVisual = document.getElementById('empty-gallery-visual');
    const grid = document.getElementById('current-images-grid');

    if (track) {
        track.innerHTML = '';
        images.forEach((fn) => {
            const slide = document.createElement('div');
            slide.className = 'insta-carousel-slide';
            const img = document.createElement('img');
            img.src = resolveMediaUrl(fn);
            img.alt = 'Foto da celebração';
            img.className = 'welcome-slide-img';
            img.style.objectFit = imageFit || 'contain';
            slide.appendChild(img);
            track.appendChild(slide);
        });
        track.classList.toggle('hidden', images.length === 0);
    }

    if (emptyVisual) {
        emptyVisual.classList.toggle('hidden', images.length > 0);
    }

    if (grid) {
        if (!images.length) {
            grid.innerHTML = '<span class="form-help">Nenhuma imagem adicionada ainda.</span>';
        } else {
            grid.innerHTML = images
                .map((fn) => {
                    const src = resolveMediaUrl(fn);
                    return `
                        <div class="manage-image-card" data-filename="${escapeHtml(fn)}">
                            <img src="${escapeHtml(src)}" alt="Miniatura da galeria" class="manage-image-thumb" data-zoom-src="${escapeHtml(src)}">
                            <button type="button" class="btn-delete-img" data-filename="${escapeHtml(fn)}" title="Remover imagem">&times;</button>
                        </div>`;
                })
                .join('');
        }
    }

    updateWelcomeCarouselCounter();
}

export function initSpaces() {
    // 1. Create Celebration Space Modal Form
    const createSpaceForm = document.getElementById('create-space-form');
    if (createSpaceForm) {
        createSpaceForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = createSpaceForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/spaces/create', {
                    method: 'POST',
                    body: new FormData(createSpaceForm)
                });
                if (data.success) {
                    showToast(data.message || 'Espaço de celebração criado!', 'success');
                    triggerConfetti();
                    const redirectUrl =
                        data.redirect_url ||
                        data.url ||
                        (data.space && data.space.slug ? `/celebrations/${encodeURIComponent(data.space.slug)}` : '/spaces');
                    setTimeout(() => {
                        window.location.href = redirectUrl;
                    }, 650);
                } else {
                    showToast(data.error || 'Erro ao criar espaço.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao criar espaço.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 2. Edit Welcome & Gallery Form (on space.html)
    const editWelcomeForm = document.getElementById('edit-welcome-form');
    if (editWelcomeForm) {
        const slug = editWelcomeForm.getAttribute('data-space-slug');
        editWelcomeForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = editWelcomeForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/welcome`, {
                    method: 'POST',
                    body: new FormData(editWelcomeForm)
                });
                if (data.success) {
                    showToast(data.message || 'Boas-vindas e galeria atualizados!', 'success');
                    const titleEl = document.getElementById('welcome-title-display');
                    const contentEl = document.getElementById('welcome-content-display');
                    const titleVal = data.title ?? document.getElementById('ew-title')?.value;
                    const contentVal = data.content ?? document.getElementById('ew-content')?.value;
                    if (titleEl && titleVal) titleEl.textContent = titleVal;
                    if (contentEl && contentVal) contentEl.textContent = contentVal;

                    const images = data.images || (data.space && data.space.images);
                    const fit = data.image_fit || document.getElementById('ew-image-fit')?.value || 'contain';
                    if (Array.isArray(images)) {
                        syncWelcomeGalleryUI(images, fit);
                    }
                    const fileInput = document.getElementById('ew-images');
                    if (fileInput) fileInput.value = '';
                    closeModal(document.getElementById('edit-welcome-modal'));
                } else {
                    showToast(data.error || 'Erro ao atualizar boas-vindas.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao atualizar boas-vindas.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 3. Delete Welcome Image & Image Zoom Preview
    const imagesGrid = document.getElementById('current-images-grid');
    const previewOverlay = document.getElementById('image-preview-overlay');
    const previewImg = document.getElementById('image-preview-img');
    const closePreviewBtn = document.getElementById('close-image-preview');

    if (imagesGrid && editWelcomeForm) {
        const slug = editWelcomeForm.getAttribute('data-space-slug');

        imagesGrid.addEventListener('click', async (e) => {
            const deleteBtn = e.target.closest('.btn-delete-img');
            if (deleteBtn) {
                const filename = deleteBtn.getAttribute('data-filename');
                if (!filename) return;
                try {
                    const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/welcome/delete-image`, {
                        method: 'POST',
                        json: { filename }
                    });
                    if (data.success) {
                        showToast(data.message || 'Imagem removida da galeria.', 'success');
                        const fit = document.getElementById('ew-image-fit')?.value || 'contain';
                        if (Array.isArray(data.images)) {
                            syncWelcomeGalleryUI(data.images, fit);
                        } else {
                            deleteBtn.closest('.manage-image-card')?.remove();
                            const remaining = Array.from(imagesGrid.querySelectorAll('.manage-image-card')).map((el) =>
                                el.getAttribute('data-filename')
                            );
                            syncWelcomeGalleryUI(remaining, fit);
                        }
                    } else {
                        showToast(data.error || 'Erro ao remover imagem.', 'error');
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao remover imagem.', 'error');
                }
                return;
            }

            const thumb = e.target.closest('.manage-image-thumb');
            if (thumb && previewOverlay && previewImg) {
                previewImg.src = thumb.getAttribute('data-zoom-src') || thumb.src;
                previewOverlay.classList.remove('hidden');
                previewOverlay.setAttribute('aria-hidden', 'false');
            }
        });
    }

    if (closePreviewBtn && previewOverlay) {
        closePreviewBtn.addEventListener('click', () => {
            previewOverlay.classList.add('hidden');
            previewOverlay.setAttribute('aria-hidden', 'true');
        });
        previewOverlay.addEventListener('click', (e) => {
            if (e.target === previewOverlay) {
                previewOverlay.classList.add('hidden');
                previewOverlay.setAttribute('aria-hidden', 'true');
            }
        });
    }

    // 4. Edit Special Message Form
    const editSpecialForm = document.getElementById('edit-special-form');
    if (editSpecialForm) {
        const slug = editSpecialForm.getAttribute('data-space-slug');
        editSpecialForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = editSpecialForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/special-message`, {
                    method: 'POST',
                    body: new FormData(editSpecialForm)
                });
                if (data.success) {
                    showToast(data.message || 'Mensagem especial atualizada!', 'success');
                    const titleDisplay = document.querySelector('#special-title-display span');
                    const contentDisplay = document.getElementById('special-content-display');
                    const newTitle = data.title ?? document.getElementById('es-title')?.value ?? '';
                    const newContent = data.content ?? document.getElementById('es-content')?.value ?? '';

                    if (titleDisplay && newTitle) titleDisplay.textContent = newTitle;
                    if (contentDisplay) {
                        contentDisplay.innerHTML = '';
                        newContent
                            .split(/\n\s*\n/)
                            .map((p) => p.trim())
                            .filter(Boolean)
                            .forEach((para, idx) => {
                                const p = document.createElement('p');
                                if (idx === 0) p.className = 'lead-text';
                                p.textContent = para;
                                contentDisplay.appendChild(p);
                            });
                    }
                    closeModal(document.getElementById('edit-special-modal'));
                } else {
                    showToast(data.error || 'Erro ao atualizar mensagem.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao atualizar mensagem.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 5. Space Settings, Invite Link & Delete Space
    const settingsForm = document.getElementById('space-settings-form');
    if (settingsForm) {
        const slug = settingsForm.getAttribute('data-space-slug');
        settingsForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = settingsForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/settings`, {
                    method: 'POST',
                    body: new FormData(settingsForm)
                });
                if (data.success) {
                    showToast(data.message || 'Configurações do espaço salvas!', 'success');
                    setTimeout(() => window.location.reload(), 500);
                } else {
                    showToast(data.error || 'Erro ao salvar configurações.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao salvar configurações.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    const inviteInput = document.getElementById('space-invite-url-input');
    if (inviteInput) {
        const relPath = inviteInput.getAttribute('data-invite-path');
        if (relPath) {
            inviteInput.value = new URL(relPath, window.location.origin).toString();
        }
    }

    const copyInviteBtn = document.getElementById('copy-invite-link-btn');
    if (copyInviteBtn && inviteInput) {
        copyInviteBtn.addEventListener('click', () => {
            copyToClipboard(inviteInput.value, 'Link secreto de convite copiado!');
        });
    }

    const regenInviteBtn = document.getElementById('regenerate-invite-btn');
    if (regenInviteBtn) {
        regenInviteBtn.addEventListener('click', async () => {
            const slug = regenInviteBtn.getAttribute('data-space-slug');
            if (!window.confirm('Gerar um novo link de convite invalidará o link anterior. Continuar?')) return;
            regenInviteBtn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/invite/regenerate`, {
                    method: 'POST'
                });
                if (data.success) {
                    const newToken = data.invite_token || '';
                    const newUrl =
                        data.invite_url ||
                        new URL(`/celebrations/${encodeURIComponent(slug)}?invite=${encodeURIComponent(newToken)}`, window.location.origin).toString();
                    if (inviteInput) inviteInput.value = newUrl;
                    showToast(data.message || 'Novo link de convite gerado!', 'success');
                } else {
                    showToast(data.error || 'Erro ao regenerar convite.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao regenerar convite.', 'error');
            } finally {
                regenInviteBtn.disabled = false;
            }
        });
    }

    const deleteSpaceBtn = document.getElementById('delete-space-btn');
    if (deleteSpaceBtn) {
        deleteSpaceBtn.addEventListener('click', async () => {
            const slug = deleteSpaceBtn.getAttribute('data-space-slug');
            if (!window.confirm('Tem certeza de que deseja apagar permanentemente este espaço de celebração?')) return;
            deleteSpaceBtn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/delete`, {
                    method: 'POST'
                });
                if (data.success) {
                    showToast(data.message || 'Espaço removido com sucesso.', 'success');
                    setTimeout(() => {
                        window.location.href = '/spaces';
                    }, 550);
                } else {
                    showToast(data.error || 'Erro ao remover espaço.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao remover espaço.', 'error');
            } finally {
                deleteSpaceBtn.disabled = false;
            }
        });
    }

    // 6. Space Terminal Commands CRUD
    const termCmdForm = document.getElementById('space-terminal-cmd-form');
    const termCmdsTbody = document.getElementById('space-terminal-cmds-tbody');

    function renderTerminalCmdsTable(commands) {
        if (!termCmdsTbody) return;
        if (!commands || !commands.length) {
            termCmdsTbody.innerHTML =
                '<tr><td colspan="3" style="text-align:center;color:var(--text-secondary);">Nenhum comando customizado ainda.</td></tr>';
            return;
        }
        termCmdsTbody.innerHTML = commands
            .map(
                (cmd) => `
                <tr data-cmd-id="${Number(cmd.id)}">
                    <td class="font-code" style="color:var(--pink-primary);font-weight:700;">${escapeHtml(cmd.command)}</td>
                    <td>${escapeHtml(cmd.response)}</td>
                    <td><button type="button" class="btn btn-xs btn-danger-outline btn-delete-space-cmd" data-cmd-id="${Number(cmd.id)}">Remover</button></td>
                </tr>`
            )
            .join('');
    }

    if (termCmdForm && termCmdsTbody) {
        const slug = termCmdForm.getAttribute('data-space-slug');

        termCmdForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const command = document.getElementById('st-cmd-name')?.value.trim() || '';
            const response = document.getElementById('st-cmd-resp')?.value.trim() || '';
            if (!command || !response) return;

            try {
                const data = await apiFetch(`/api/spaces/${encodeURIComponent(slug)}/terminal/commands`, {
                    method: 'POST',
                    json: { command, response }
                });
                if (data.success) {
                    showToast(data.message || 'Comando salvo no terminal!', 'success');
                    termCmdForm.reset();
                    if (Array.isArray(data.commands)) {
                        renderTerminalCmdsTable(data.commands);
                    } else {
                        const refreshed = await apiFetch(`/api/spaces/${encodeURIComponent(slug)}/terminal/commands`);
                        renderTerminalCmdsTable(refreshed.commands || []);
                    }
                } else {
                    showToast(data.error || 'Erro ao salvar comando.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao salvar comando.', 'error');
            }
        });

        termCmdsTbody.addEventListener('click', async (e) => {
            const delBtn = e.target.closest('.btn-delete-space-cmd');
            if (!delBtn) return;
            const cmdId = delBtn.getAttribute('data-cmd-id');
            if (!cmdId) return;
            try {
                const data = await apiFetch(
                    `/api/spaces/${encodeURIComponent(slug)}/terminal/commands/${encodeURIComponent(cmdId)}`,
                    { method: 'DELETE' }
                );
                if (data.success) {
                    showToast(data.message || 'Comando removido.', 'success');
                    delBtn.closest('tr')?.remove();
                    if (!termCmdsTbody.querySelector('tr[data-cmd-id]')) {
                        renderTerminalCmdsTable([]);
                    }
                } else {
                    showToast(data.error || 'Erro ao remover comando.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao remover comando.', 'error');
            }
        });
    }

    // 7. Mural: Toggle Optional Dev Snippet & Create Wish
    const toggleWishSnippetBtn = document.getElementById('toggle-wish-snippet-btn');
    const wishSnippetGroup = document.getElementById('wish-snippet-group');
    if (toggleWishSnippetBtn && wishSnippetGroup) {
        toggleWishSnippetBtn.addEventListener('click', () => {
            wishSnippetGroup.classList.toggle('hidden');
        });
    }

    const wishForm = document.getElementById('wish-form');
    const wishesList = document.getElementById('wishes-list');

    if (wishForm && wishesList) {
        const slug = wishForm.getAttribute('data-space-slug');
        const canEdit = wishesList.getAttribute('data-can-edit') === 'true';
        const currentUserId = document.body.dataset.currentUserId || '';

        wishForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = wishForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/wishes`, {
                    method: 'POST',
                    body: new FormData(wishForm)
                });
                if (data.success) {
                    showToast(data.message || 'Felicitação publicada no mural!', 'success');
                    triggerConfetti();

                    const wish = data.wish;
                    if (wish) {
                        wishesList.insertAdjacentHTML('afterbegin', renderWishCardHtml(wish, canEdit, currentUserId));
                        wishesList.scrollTo({ left: 0, behavior: 'smooth' });
                        updateMuralCarouselCounter();
                    }
                    const msgInput = document.getElementById('wish-message');
                    const codeInput = document.getElementById('wish-code-snippet');
                    if (msgInput) msgInput.value = '';
                    if (codeInput) codeInput.value = '';
                    if (wishSnippetGroup) wishSnippetGroup.classList.add('hidden');
                } else {
                    showToast(data.error || 'Não foi possível enviar felicitação.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao publicar felicitação.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 8. Mural Delegated Actions: React, Pin, Delete, Toggle Replies, Submit Reply
    if (wishesList) {
        const slug = wishesList.getAttribute('data-space-slug');

        wishesList.addEventListener('click', async (e) => {
            // Multi-reaction
            const reactBtn = e.target.closest('.btn-wish-react');
            if (reactBtn) {
                const wishId = reactBtn.getAttribute('data-wish-id');
                const reactionType = reactBtn.getAttribute('data-reaction');
                try {
                    const data = await apiFetch(`/api/wishes/${encodeURIComponent(wishId)}/react`, {
                        method: 'POST',
                        json: { reaction_type: reactionType }
                    });
                    if (data.success) {
                        const bar = wishesList.querySelector(`[data-wish-reactions="${CSS.escape(wishId)}"]`);
                        if (bar) {
                            const counts = data.reaction_counts || {};
                            bar.querySelectorAll('.btn-wish-react').forEach((btn) => {
                                const rKey = btn.getAttribute('data-reaction');
                                btn.classList.toggle('active', data.my_reaction === rKey);
                                const countEl = btn.querySelector('.reaction-count');
                                if (countEl) countEl.textContent = String(Number(counts[rKey] || 0));
                            });
                        }
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao reagir à felicitação.', 'error');
                }
                return;
            }

            // Pin / Unpin Wish
            const pinBtn = e.target.closest('.btn-pin-wish');
            if (pinBtn) {
                const wishId = pinBtn.getAttribute('data-wish-id');
                try {
                    const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/wishes/${encodeURIComponent(wishId)}/pin`, {
                        method: 'POST'
                    });
                    if (data.success) {
                        showToast(data.message || 'Estado de fixação atualizado!', 'success');
                        setTimeout(() => window.location.reload(), 450);
                    } else {
                        showToast(data.error || 'Erro ao fixar felicitação.', 'error');
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao fixar felicitação.', 'error');
                }
                return;
            }

            // Delete Wish
            const delBtn = e.target.closest('.btn-delete-wish');
            if (delBtn) {
                const wishId = delBtn.getAttribute('data-wish-id');
                if (!window.confirm('Remover esta felicitação do mural?')) return;
                try {
                    const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/wishes/${encodeURIComponent(wishId)}/delete`, {
                        method: 'POST'
                    });
                    if (data.success) {
                        showToast(data.message || 'Felicitação removida.', 'success');
                        delBtn.closest('.wish-scroll-card')?.remove();
                        updateMuralCarouselCounter();
                    } else {
                        showToast(data.error || 'Erro ao remover felicitação.', 'error');
                    }
                } catch (err) {
                    showToast(err.message || 'Erro ao remover felicitação.', 'error');
                }
                return;
            }

            // Toggle Replies Drawer
            const repliesBtn = e.target.closest('.btn-toggle-wish-replies');
            if (repliesBtn) {
                const wishId = repliesBtn.getAttribute('data-wish-id');
                const drawer = document.getElementById(`wish-replies-${wishId}`);
                if (drawer) drawer.classList.toggle('hidden');
            }
        });

        wishesList.addEventListener('submit', async (e) => {
            const replyForm = e.target.closest('.wish-reply-form');
            if (!replyForm) return;
            e.preventDefault();

            const wishId = replyForm.getAttribute('data-wish-id');
            const input = replyForm.querySelector('input[name="content"]');
            const content = input ? input.value.trim() : '';
            if (!content) return;

            const wizardRoot = document.getElementById('celebration-wizard');
            const inviteToken = wizardRoot ? wizardRoot.getAttribute('data-invite-token') || '' : '';

            try {
                const payload = { content };
                if (inviteToken) payload.invite_token = inviteToken;

                const data = await apiFetch(`/spaces/${encodeURIComponent(slug)}/wishes/${encodeURIComponent(wishId)}/reply`, {
                    method: 'POST',
                    json: payload
                });

                if (data.success && data.reply) {
                    const reply = data.reply;
                    const list = document.getElementById(`wish-replies-list-${wishId}`);
                    if (list) {
                        list.insertAdjacentHTML(
                            'beforeend',
                            `
                            <div class="comment-item">
                                <div class="comment-header">
                                    <a href="/@${encodeURIComponent(reply.author_username || '')}" class="comment-author">
                                        <span>${escapeHtml(reply.author_name || 'Dev')}</span>
                                        <span class="handle-link">@${escapeHtml(reply.author_username || '')}</span>
                                    </a>
                                    <span class="wish-time">${escapeHtml(reply.created_at || 'Agora')}</span>
                                </div>
                                <div class="comment-body">${escapeHtml(reply.content)}</div>
                            </div>`
                        );
                    }
                    const countEl = document.getElementById(`wish-replies-count-${wishId}`);
                    if (countEl) {
                        countEl.textContent = String(Number(countEl.textContent || 0) + 1);
                    }
                    if (input) input.value = '';
                    showToast('Resposta enviada!', 'success');
                } else {
                    showToast(data.error || 'Erro ao enviar resposta.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao enviar resposta.', 'error');
            }
        });
    }
}
