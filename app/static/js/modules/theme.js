/**
 * Gerenciador de Modo Claro / Escuro (Dark Mode) com persistência em localStorage
 * e sincronização automática com prefers-color-scheme.
 */

import { t } from './i18n.js';
import { showToast } from './utils.js';

const THEME_KEY = 'elos_theme';

export function getActiveTheme() {
    const attr = document.documentElement.getAttribute('data-theme');
    if (attr === 'dark' || attr === 'light') return attr;
    return window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

function syncThemeToggleUI(theme) {
    const btn = document.getElementById('theme-toggle-btn');
    if (!btn) return;
    const isDark = theme === 'dark';
    const sunIcon = btn.querySelector('.theme-icon-sun');
    const moonIcon = btn.querySelector('.theme-icon-moon');
    if (sunIcon) sunIcon.classList.toggle('hidden', !isDark);
    if (moonIcon) moonIcon.classList.toggle('hidden', isDark);
    btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
    btn.setAttribute('title', isDark ? t('js.theme_light_on', 'Modo claro') : t('js.theme_dark_on', 'Modo escuro'));
}

export function applyTheme(theme, persist = false) {
    const normalized = theme === 'dark' ? 'dark' : 'light';
    document.documentElement.setAttribute('data-theme', normalized);
    document.documentElement.style.colorScheme = normalized;
    syncThemeToggleUI(normalized);

    if (persist) {
        try {
            localStorage.setItem(THEME_KEY, normalized);
        } catch (_err) {
            // Ignora modo privado sem storage
        }
    }
}

export function initTheme() {
    const initial = getActiveTheme();
    applyTheme(initial, false);

    const toggleBtn = document.getElementById('theme-toggle-btn');
    if (toggleBtn) {
        toggleBtn.addEventListener('click', () => {
            const next = getActiveTheme() === 'dark' ? 'light' : 'dark';
            applyTheme(next, true);
            showToast(
                next === 'dark' ? t('js.theme_dark_on', 'Modo escuro ativado') : t('js.theme_light_on', 'Modo claro ativado'),
                'info'
            );
        });
    }

    if (window.matchMedia) {
        const media = window.matchMedia('(prefers-color-scheme: dark)');
        media.addEventListener('change', (e) => {
            let saved = null;
            try {
                saved = localStorage.getItem(THEME_KEY);
            } catch (_err) {
                saved = null;
            }
            if (!saved) {
                applyTheme(e.matches ? 'dark' : 'light', false);
            }
        });
    }
}
