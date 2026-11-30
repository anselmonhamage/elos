/**
 * Header responsivo, menu "+ Criar" e Pesquisa Global com autocomplete (debounce 250ms).
 */

import { t } from './i18n.js';
import { renderIcon } from './icons.js';
import { apiFetch, escapeHtml, safeUrl } from './utils.js';

export function initHeader() {
    // 1. Responsive Sidebar Toggle (Mobile Drawer <= 960px + Collapsible Desktop Sidebar > 960px)
    const toggleBtn = document.getElementById('header-toggle-btn');
    const sidebar = document.getElementById('app-sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');
    const closeBtn = document.getElementById('sidebar-close-btn');
    const createToggle = document.getElementById('create-menu-toggle');
    const createDropdown = document.getElementById('create-menu-dropdown');

    const closeCreateDropdown = () => {
        if (createDropdown) createDropdown.classList.add('hidden');
        if (createToggle) createToggle.setAttribute('aria-expanded', 'false');
    };

    if (toggleBtn && sidebar) {
        const mobileMq = window.matchMedia('(max-width: 960px)');
        const isMobileViewport = () => mobileMq.matches;

        const setMobileSidebarOpen = (isOpen) => {
            sidebar.classList.toggle('open', isOpen);
            if (backdrop) backdrop.classList.toggle('open', isOpen);
            document.body.classList.toggle('sidebar-open', isOpen);
            toggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
            const openIcon = toggleBtn.querySelector('.icon-open');
            const closeIcon = toggleBtn.querySelector('.icon-close');
            if (openIcon) openIcon.classList.toggle('hidden', isOpen);
            if (closeIcon) closeIcon.classList.toggle('hidden', !isOpen);
            if (!isOpen) closeCreateDropdown();
        };

        const setDesktopSidebarCollapsed = (collapsed) => {
            document.documentElement.classList.toggle('sidebar-collapsed', collapsed);
            toggleBtn.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
            try {
                localStorage.setItem('elos_sidebar_collapsed', collapsed ? 'true' : 'false');
            } catch {
                // ignore storage errors
            }
            if (collapsed) closeCreateDropdown();
        };

        const syncAriaState = () => {
            if (isMobileViewport()) {
                const isOpen = sidebar.classList.contains('open');
                toggleBtn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
            } else {
                setMobileSidebarOpen(false);
                const isCollapsed = document.documentElement.classList.contains('sidebar-collapsed');
                toggleBtn.setAttribute('aria-expanded', isCollapsed ? 'false' : 'true');
            }
        };

        syncAriaState();
        if (typeof mobileMq.addEventListener === 'function') {
            mobileMq.addEventListener('change', syncAriaState);
        }

        toggleBtn.addEventListener('click', () => {
            if (isMobileViewport()) {
                setMobileSidebarOpen(!sidebar.classList.contains('open'));
            } else {
                const isCollapsed = document.documentElement.classList.contains('sidebar-collapsed');
                setDesktopSidebarCollapsed(!isCollapsed);
            }
        });

        if (closeBtn) {
            closeBtn.addEventListener('click', () => {
                if (isMobileViewport()) {
                    setMobileSidebarOpen(false);
                } else {
                    setDesktopSidebarCollapsed(true);
                }
            });
        }

        if (backdrop) {
            backdrop.addEventListener('click', () => setMobileSidebarOpen(false));
        }

        sidebar.addEventListener('click', (e) => {
            if (!sidebar.classList.contains('open')) return;
            const autoCloseTrigger = e.target.closest(
                'a, .space-section-trigger, .btn-share-space, #open-space-settings-btn, #open-login-btn, #open-register-btn, #open-profile-btn, #open-notifications-btn, #open-admin-btn, #open-create-post-btn, #open-create-space-btn, [data-open-modal]'
            );
            if (autoCloseTrigger) {
                setMobileSidebarOpen(false);
            }
        });

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && sidebar.classList.contains('open')) {
                setMobileSidebarOpen(false);
            }
        });
    }

    // 2. "+ Criar" Dropdown Menu
    if (createToggle && createDropdown) {
        createToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = createDropdown.classList.toggle('hidden');
            createToggle.setAttribute('aria-expanded', isHidden ? 'false' : 'true');
        });

        document.addEventListener('click', (e) => {
            if (!createDropdown.contains(e.target) && !createToggle.contains(e.target)) {
                closeCreateDropdown();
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
                searchResults.innerHTML = `<div class="search-empty">${escapeHtml(t('js.search_empty', 'Nenhum resultado encontrado.'))}</div>`;
                searchResults.classList.remove('hidden');
                return;
            }

            let html = '';

            if (users.length) {
                html += `<div class="search-section-label">${escapeHtml(t('js.search_devs', 'Pessoas'))}</div>`;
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
                html += `<div class="search-section-label">${escapeHtml(t('js.search_spaces', 'Celebrações'))}</div>`;
                spaces.slice(0, 4).forEach((sp) => {
                    html += `
                        <a href="/celebrations/${encodeURIComponent(sp.slug)}" class="search-result-item">
                            <span class="avatar-circle search-result-icon">${renderIcon('gift', 14)}</span>
                            <div>
                                <div class="search-result-title">${escapeHtml(sp.title)}</div>
                                <div class="search-result-sub">@${escapeHtml(sp.owner_username || '')} · ${Number(sp.wishes_count || 0)}</div>
                            </div>
                        </a>`;
                });
            }

            if (posts.length) {
                html += `<div class="search-section-label">${escapeHtml(t('js.search_posts', 'Publicações'))}</div>`;
                posts.slice(0, 4).forEach((p) => {
                    const targetUrl = `/explore?q=${encodeURIComponent(p.title || query)}`;
                    html += `
                        <a href="${targetUrl}" class="search-result-item">
                            <span class="avatar-circle search-result-icon">${renderIcon('message-square', 14)}</span>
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
