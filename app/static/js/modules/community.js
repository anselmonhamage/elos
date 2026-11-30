/**
 * Comunidade Dev (DevPosts):
 * - Criar Partilha (POST /api/posts)
 * - Apagar Partilha (DELETE /api/posts/<id>)
 * - Reações múltiplas (POST /api/posts/<id>/react)
 * - Guardar / Remover dos Guardados (POST /api/posts/<id>/bookmark)
 * - Comentários (GET/POST /api/posts/<id>/comments, DELETE)
 */

import { t } from './i18n.js';
import { closeModal } from './modals.js';
import { apiFetch, escapeHtml, safeUrl, showToast } from './utils.js';

function renderCommentHtml(comment, postId, currentUserId) {
    const avatarHtml = comment.author_avatar
        ? `<img src="${escapeHtml(safeUrl(comment.author_avatar))}" alt="${escapeHtml(comment.author_name)}" class="avatar-circle" style="width:24px;height:24px;font-size:0.68rem;">`
        : `<span class="avatar-circle" style="width:24px;height:24px;font-size:0.68rem;">${escapeHtml(comment.author_initials || 'EL')}</span>`;

    const canDelete = currentUserId && Number(comment.user_id) === Number(currentUserId);
    const deleteBtn = canDelete
        ? `<button type="button" class="btn btn-xs btn-ghost btn-delete-comment" data-post-id="${Number(postId)}" data-comment-id="${Number(comment.id)}" title="Remover comentário">&times;</button>`
        : '';

    return `
        <div class="comment-item" data-comment-id="${Number(comment.id)}">
            <div class="comment-header">
                <a href="/@${encodeURIComponent(comment.author_username || '')}" class="comment-author">
                    ${avatarHtml}
                    <span>${escapeHtml(comment.author_name || t('js.default_member', 'Membro'))}</span>
                    <span class="handle-link">@${escapeHtml(comment.author_username || '')}</span>
                </a>
                <div style="display:flex;align-items:center;gap:8px;">
                    <span class="wish-time">${escapeHtml(comment.created_at || 'Agora')}</span>
                    ${deleteBtn}
                </div>
            </div>
            <div class="comment-body">${escapeHtml(comment.content)}</div>
        </div>`;
}

export function initCommunity() {
    // 1. Create Post Modal Interactions (type pills + collapsible code block)
    const postTypePills = document.getElementById('cp-post-type-pills');
    const postTypeInput = document.getElementById('cp-post-type');
    const toggleCodeBtn = document.getElementById('toggle-post-code-btn');
    const codeSection = document.getElementById('post-code-section');

    if (postTypePills && postTypeInput) {
        postTypePills.addEventListener('click', (e) => {
            const option = e.target.closest('.post-type-option');
            if (!option) return;
            const selected = option.getAttribute('data-post-type') || 'milestone';
            postTypeInput.value = selected;
            postTypePills.querySelectorAll('.post-type-option').forEach((btn) => {
                btn.classList.toggle('active', btn === option);
            });
            if (selected === 'snippet' && codeSection) {
                codeSection.classList.remove('hidden');
            }
        });
    }

    if (toggleCodeBtn && codeSection) {
        toggleCodeBtn.addEventListener('click', () => {
            codeSection.classList.toggle('hidden');
        });
    }

    // 2. Submit New DevPost (POST /api/posts)
    const createPostForm = document.getElementById('create-post-form');
    if (createPostForm) {
        createPostForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = createPostForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;

            const formData = new FormData(createPostForm);
            const payload = {
                post_type: String(formData.get('post_type') || 'milestone'),
                title: String(formData.get('title') || '').trim(),
                body: String(formData.get('body') || '').trim(),
                code_snippet: String(formData.get('code_snippet') || ''),
                code_language: String(formData.get('code_language') || '').trim(),
                tags: String(formData.get('tags') || '').trim(),
                visibility: String(formData.get('visibility') || 'public'),
                celebration_space_slug: String(formData.get('celebration_space_slug') || '').trim()
            };

            try {
                let data;
                try {
                    data = await apiFetch('/api/posts', {
                        method: 'POST',
                        body: formData
                    });
                } catch (err) {
                    if (err.status === 415) {
                        data = await apiFetch('/api/posts', {
                            method: 'POST',
                            json: payload
                        });
                    } else {
                        throw err;
                    }
                }

                if (data.success) {
                    showToast(data.message || 'Publicação criada com sucesso!', 'success');
                    createPostForm.reset();
                    closeModal(document.getElementById('create-post-modal'));
                    setTimeout(() => {
                        if (window.location.pathname === '/posts/new') {
                            window.location.href = '/';
                        } else {
                            window.location.reload();
                        }
                    }, 500);
                } else {
                    showToast(data.error || 'Erro ao publicar partilha.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao publicar partilha.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 3. Delegated Post Actions: React, Bookmark, Toggle Comments, Delete Post, Delete Comment
    const currentUserId = document.body.dataset.currentUserId || '';

    document.addEventListener('click', async (e) => {
        // Multi-Reaction
        const reactBtn = e.target.closest('.btn-post-react');
        if (reactBtn) {
            const postId = reactBtn.getAttribute('data-post-id');
            const reactionType = reactBtn.getAttribute('data-reaction');
            if (!postId || !reactionType) return;

            try {
                const data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}/react`, {
                    method: 'POST',
                    json: { reaction_type: reactionType }
                });
                if (data.success) {
                    const bar = document.querySelector(`[data-post-reactions="${CSS.escape(postId)}"]`);
                    if (bar) {
                        const counts = data.reaction_counts || {};
                        bar.querySelectorAll('.btn-post-react').forEach((btn) => {
                            const rKey = btn.getAttribute('data-reaction');
                            btn.classList.toggle('active', data.my_reaction === rKey);
                            const countEl = btn.querySelector('.reaction-count');
                            if (countEl) countEl.textContent = String(Number(counts[rKey] || 0));
                        });
                    }
                }
            } catch (err) {
                showToast(err.message || 'Faça login para reagir às publicações.', 'error');
            }
            return;
        }

        // Bookmark Toggle
        const bookmarkBtn = e.target.closest('.btn-bookmark-post');
        if (bookmarkBtn) {
            const postId = bookmarkBtn.getAttribute('data-post-id');
            if (!postId) return;

            try {
                const data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}/bookmark`, {
                    method: 'POST',
                    json: {}
                });
                if (data.success) {
                    const saved = Boolean(data.bookmarked ?? data.is_bookmarked);
                    bookmarkBtn.classList.toggle('bookmarked', saved);
                    const svg = bookmarkBtn.querySelector('svg');
                    const span = bookmarkBtn.querySelector('span');
                    if (svg) svg.setAttribute('fill', saved ? 'currentColor' : 'none');
                    if (span) span.textContent = saved ? 'Guardado' : 'Guardar';
                    showToast(data.message || (saved ? 'Publicação guardada!' : 'Removida dos guardados.'), 'success');
                }
            } catch (err) {
                showToast(err.message || 'Faça login para guardar publicações.', 'error');
            }
            return;
        }

        // Delete Post
        const deletePostBtn = e.target.closest('.btn-delete-post');
        if (deletePostBtn) {
            const postId = deletePostBtn.getAttribute('data-post-id');
            if (!postId) return;
            if (!window.confirm('Tem certeza de que deseja apagar esta publicação?')) return;

            try {
                let data;
                try {
                    data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}`, { method: 'DELETE' });
                } catch (err) {
                    if (err.status === 405) {
                        data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}/delete`, { method: 'POST' });
                    } else {
                        throw err;
                    }
                }
                if (data.success) {
                    showToast(data.message || 'Publicação apagada.', 'success');
                    deletePostBtn.closest('.post-card')?.remove();
                } else {
                    showToast(data.error || 'Erro ao apagar publicação.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao apagar publicação.', 'error');
            }
            return;
        }

        // Toggle Comments Drawer + Lazy Load
        const toggleCommentsBtn = e.target.closest('.btn-toggle-comments');
        if (toggleCommentsBtn) {
            const postId = toggleCommentsBtn.getAttribute('data-post-id');
            const drawer = document.getElementById(`post-comments-${postId}`);
            const listEl = document.getElementById(`post-comments-list-${postId}`);
            if (!drawer || !listEl) return;

            const isNowHidden = drawer.classList.toggle('hidden');
            toggleCommentsBtn.setAttribute('aria-expanded', isNowHidden ? 'false' : 'true');

            if (!isNowHidden && drawer.getAttribute('data-loaded') !== 'true') {
                listEl.innerHTML = '<p class="form-help">Carregando comentários...</p>';
                try {
                    const data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}/comments`);
                    const comments = data.comments || data.items || [];
                    drawer.setAttribute('data-loaded', 'true');
                    if (!comments.length) {
                        listEl.innerHTML = '<p class="form-help">Ainda sem comentários. Inicie a conversa!</p>';
                    } else {
                        listEl.innerHTML = comments.map((c) => renderCommentHtml(c, postId, currentUserId)).join('');
                    }
                } catch (err) {
                    listEl.innerHTML = `<p class="form-help" style="color:var(--danger);">${escapeHtml(err.message || 'Erro ao carregar comentários.')}</p>`;
                }
            }
            return;
        }

        // Delete Comment
        const deleteCommentBtn = e.target.closest('.btn-delete-comment');
        if (deleteCommentBtn) {
            const postId = deleteCommentBtn.getAttribute('data-post-id');
            const commentId = deleteCommentBtn.getAttribute('data-comment-id');
            if (!commentId) return;

            try {
                let data;
                try {
                    data = await apiFetch(
                        `/api/posts/${encodeURIComponent(postId)}/comments/${encodeURIComponent(commentId)}`,
                        { method: 'DELETE' }
                    );
                } catch (err) {
                    if (err.status === 404 || err.status === 405) {
                        data = await apiFetch(`/api/comments/${encodeURIComponent(commentId)}`, { method: 'DELETE' });
                    } else {
                        throw err;
                    }
                }
                if (data.success) {
                    deleteCommentBtn.closest('.comment-item')?.remove();
                    const countEl = document.getElementById(`post-comments-count-${postId}`);
                    if (countEl) {
                        countEl.textContent = String(Math.max(0, Number(countEl.textContent || 0) - 1));
                    }
                    showToast('Comentário removido.');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao remover comentário.', 'error');
            }
        }
    });

    // 4. Submit Comment (POST /api/posts/<id>/comments)
    document.addEventListener('submit', async (e) => {
        const commentForm = e.target.closest('.post-comment-form');
        if (!commentForm) return;
        e.preventDefault();

        const postId = commentForm.getAttribute('data-post-id');
        const input = commentForm.querySelector('input[name="content"]');
        const content = input ? input.value.trim() : '';
        if (!postId || !content) return;

        const btn = commentForm.querySelector('button[type="submit"]');
        if (btn) btn.disabled = true;

        try {
            const data = await apiFetch(`/api/posts/${encodeURIComponent(postId)}/comments`, {
                method: 'POST',
                json: { content }
            });
            if (data.success && data.comment) {
                const listEl = document.getElementById(`post-comments-list-${postId}`);
                if (listEl) {
                    if (!listEl.querySelector('.comment-item')) {
                        listEl.innerHTML = '';
                    }
                    listEl.insertAdjacentHTML('beforeend', renderCommentHtml(data.comment, postId, currentUserId));
                }
                const countEl = document.getElementById(`post-comments-count-${postId}`);
                if (countEl) {
                    countEl.textContent = String(
                        data.comments_count !== undefined
                            ? Number(data.comments_count)
                            : Number(countEl.textContent || 0) + 1
                    );
                }
                if (input) input.value = '';
                showToast('Comentário publicado!', 'success');
            } else {
                showToast(data.error || 'Erro ao comentar.', 'error');
            }
        } catch (err) {
            showToast(err.message || 'Erro ao enviar comentário.', 'error');
        } finally {
            if (btn) btn.disabled = false;
        }
    });
}
