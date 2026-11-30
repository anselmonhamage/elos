/**
 * Módulo de internacionalização (i18n) no frontend + seletor de idioma (PT / EN / ES).
 */

import { apiFetch } from './utils.js';

let cachedBundle = null;

function loadBundle() {
    if (cachedBundle) return cachedBundle;
    const el = document.getElementById('elos-i18n-data');
    if (el && el.textContent) {
        try {
            cachedBundle = JSON.parse(el.textContent);
            return cachedBundle;
        } catch (_err) {
            cachedBundle = {};
        }
    }
    cachedBundle = {};
    return cachedBundle;
}

export function t(key, fallback = '', params = null) {
    const bundle = loadBundle();
    let text = Object.prototype.hasOwnProperty.call(bundle, key) ? bundle[key] : (fallback || key);
    if (params && typeof text === 'string') {
        Object.keys(params).forEach((k) => {
            text = text.replace(new RegExp(`\\{${k}\\}`, 'g'), String(params[k]));
        });
    }
    return text;
}

export function initLanguageSwitcher() {
    const langWrap = document.getElementById('lang-switcher-wrap');
    const langToggle = document.getElementById('lang-switcher-btn');
    const langMenu = document.getElementById('lang-switcher-menu');

    if (langToggle && langMenu) {
        langToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            const isHidden = langMenu.classList.toggle('hidden');
            langToggle.setAttribute('aria-expanded', isHidden ? 'false' : 'true');
        });

        document.addEventListener('click', (e) => {
            if (langWrap && !langWrap.contains(e.target)) {
                langMenu.classList.add('hidden');
                langToggle.setAttribute('aria-expanded', 'false');
            }
        });

        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && !langMenu.classList.contains('hidden')) {
                langMenu.classList.add('hidden');
                langToggle.setAttribute('aria-expanded', 'false');
            }
        });
    }

    document.querySelectorAll('[data-set-lang]').forEach((btn) => {
        btn.addEventListener('click', async (e) => {
            e.preventDefault();
            const lang = btn.getAttribute('data-set-lang');
            if (!lang) return;
            try {
                await apiFetch('/api/preferences/locale', {
                    method: 'POST',
                    json: { lang }
                });
                const url = new URL(window.location.href);
                url.searchParams.delete('lang');
                window.location.assign(url.toString());
            } catch (_err) {
                window.location.assign(`/set-language/${encodeURIComponent(lang)}`);
            }
        });
    });
}
