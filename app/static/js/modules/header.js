/**
 * Header responsivo, menu "+ Criar" e Pesquisa Global com autocomplete (debounce 250ms).
 */

import { apiFetch, escapeHtml, safeUrl } from './utils.js';

export function initHeader() {
    // 1. Mobile Hamburger Toggle
    const toggleBtn = document.getElementById('header-toggle-btn');
    const navExpandable = document.getElementById('header-nav-expandable');

    if (toggleBtn && navExpandable) {
        toggleBtn.addEventListener('click', () => {
            const isOpen = navExpandable.classList.toggle('open');
            toggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
        });
    }

    // 2. "+ Criar" Dropdown Menu
    const createToggle = document.getElementById('create-menu-toggle');
    const createDropdown = document.getElementById('create-menu-dropdown');

    if (createToggle && createDropdown) {
        createToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = createDropdown.classList.toggle('hidden');
            createToggle.setAttribute('aria-expanded', isHidden ? 'false' : 'true');
        });

        document.addEventListener('click', (e) => {
            if (!createDropdown.contains(e.target) && e.target !== createToggle) {
                createDropdown.classList.add('hidden');
                createToggle.setAttribute('aria-expanded', 'false');
            }
        });
    }

    // 3. Global Live Search (GET /api/search?q=...)
    const searchInput = document.getElementById('global-search-input');
    const searchResults = document.getElementById('global-search-results');

    if (searchInput && searchResults) {
        let debounceTimer = null;

        const renderResults = (data, query) => {
            const users = data.users || [];
            const spaces = data.spaces || [];
            const posts = data.posts || [];

            if (!users.length && !spaces.length && !posts.length) {
                searchResults.innerHTML = `<div class="search-empty">Nenhum resultado para "${escapeHtml(query)}".</div>`;
                searchResults.classList.remove('hidden');
                return;
            }

            let html = '';

            if (users.length) {
                html += `<div class="search-section-label">Devs</div>`;
                users.slice(0, 4).forEach((u) => {
                    const avatarHtml = u.profile_image
                        ? `<img src="${escapeHtml(safeUrl(u.profile_image))}" alt="${escapeHtml(u.name)}" class="avatar-circle" style="width:28px;height:28px;">`
                        : `<span class="avatar-circle" style="width:28px;height:28px;font-size:0.7rem;">${escapeHtml(u.initials || 'EL')}</span>`;
                    html += `
                        <a href="/@${encodeURIComponent(u.username)}" class="search-result-item">
                            ${avatarHtml}
                            <div>
                                <div class="search-result-title">${escapeHtml(u.name)}</div>
                                <div class="search-result-sub font-code">@${escapeHtml(u.username)}${u.headline ? ' · ' + escapeHtml(u.headline) : ''}</div>
                            </div>
                        </a>`;
                });
            }

            if (spaces.length) {
                html += `<div class="search-section-label">Celebrações</div>`;
                spaces.slice(0, 4).forEach((sp) => {
                    html += `
                        <a href="/celebrations/${encodeURIComponent(sp.slug)}" class="search-result-item">
                            <span class="avatar-circle" style="width:28px;height:28px;font-size:0.76rem;">🎉</span>
                            <div>
                                <div class="search-result-title">${escapeHtml(sp.title)}</div>
                                <div class="search-result-sub">@${escapeHtml(sp.owner_username || '')} · ${Number(sp.wishes_count || 0)} recados</div>
                            </div>
                        </a>`;
                });
            }

            if (posts.length) {
                html += `<div class="search-section-label">Publicações Dev</div>`;
                posts.slice(0, 4).forEach((p) => {
                    const targetUrl = `/explore?q=${encodeURIComponent(p.title || query)}`;
                    html += `
                        <a href="${targetUrl}" class="search-result-item">
                            <span class="avatar-circle" style="width:28px;height:28px;font-size:0.74rem;">💻</span>
                            <div>
                                <div class="search-result-title">${escapeHtml(p.title)}</div>
                                <div class="search-result-sub">por @${escapeHtml(p.author_username || '')}</div>
                            </div>
                        </a>`;
                });
            }

            searchResults.innerHTML = html;
            searchResults.classList.remove('hidden');
        };

        searchInput.addEventListener('input', () => {
            const q = searchInput.value.trim();
            if (debounceTimer) clearTimeout(debounceTimer);

            if (q.length < 2) {
                searchResults.classList.add('hidden');
                searchResults.innerHTML = '';
                return;
            }

            debounceTimer = setTimeout(async () => {
                try {
                    const data = await apiFetch(`/api/search?q=${encodeURIComponent(q)}`);
                    renderResults(data, q);
                } catch {
                    searchResults.classList.add('hidden');
                }
            }, 250);
        });

        searchInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && searchInput.value.trim()) {
                window.location.href = `/explore?q=${encodeURIComponent(searchInput.value.trim())}`;
            } else if (e.key === 'Escape') {
                searchResults.classList.add('hidden');
            }
        });

        document.addEventListener('click', (e) => {
            if (!searchResults.contains(e.target) && e.target !== searchInput) {
                searchResults.classList.add('hidden');
            }
        });
    }
}
