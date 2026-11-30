/**
 * Utilitários centrais do Elos: CSRF, XSS escaping, apiFetch, Toast e Clipboard.
 */

import { renderIcon } from './icons.js';

export function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute('content')) {
        return meta.getAttribute('content');
    }
    const input = document.querySelector('input[name="csrf_token"]');
    return input ? input.value : '';
}

export function escapeHtml(str) {
    if (str === null || str === undefined) return '';
    return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

export function safeUrl(url) {
    if (!url) return '/';
    const cleaned = String(url).trim();
    if (cleaned.startsWith('/') || cleaned.startsWith('http://') || cleaned.startsWith('https://')) {
        return cleaned;
    }
    return '/';
}

let toastTimer = null;

export function showToast(message, type = 'info') {
    const toast = document.getElementById('toast');
    if (!toast) return;

    const iconName = type === 'success' ? 'check-circle' : type === 'error' ? 'alert-circle' : 'info';
    toast.innerHTML = `<span class="toast-icon">${renderIcon(iconName, 16)}</span><span class="toast-text">${escapeHtml(String(message || ''))}</span>`;
    toast.classList.remove('hidden', 'toast-error', 'toast-success');
    if (type === 'error') {
        toast.classList.add('toast-error');
    } else if (type === 'success') {
        toast.classList.add('toast-success');
    }

    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
        toast.classList.add('hidden');
    }, 3400);
}

export async function copyToClipboard(text, successMsg = 'Copiado para a área de transferência!') {
    try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
            await navigator.clipboard.writeText(text);
        } else {
            const area = document.createElement('textarea');
            area.value = text;
            area.style.position = 'fixed';
            area.style.opacity = '0';
            document.body.appendChild(area);
            area.select();
            document.execCommand('copy');
            document.body.removeChild(area);
        }
        showToast(successMsg, 'success');
        return true;
    } catch {
        showToast('Não foi possível copiar automaticamente.', 'error');
        return false;
    }
}

export function resolveMediaUrl(filename) {
    if (!filename) return '';
    const raw = String(filename).trim();
    if (raw.startsWith('http://') || raw.startsWith('https://') || raw.startsWith('/')) {
        return raw;
    }
    if (raw.startsWith('hero_')) {
        return `/static/uploads/${raw}`;
    }
    return `/static/images/${raw}`;
}

export async function apiFetch(url, options = {}) {
    const opts = { credentials: 'same-origin', ...options };
    const method = (opts.method || 'GET').toUpperCase();
    const headers = new Headers(opts.headers || {});

    if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
        const csrf = getCsrfToken();
        if (csrf && !headers.has('X-CSRFToken')) {
            headers.set('X-CSRFToken', csrf);
        }
    }

    if (opts.json !== undefined) {
        headers.set('Content-Type', 'application/json');
        opts.body = JSON.stringify(opts.json);
        delete opts.json;
    }

    opts.headers = headers;

    const response = await fetch(url, opts);
    const contentType = response.headers.get('content-type') || '';
    let data = null;

    if (contentType.includes('application/json')) {
        data = await response.json().catch(() => ({}));
    } else {
        const text = await response.text().catch(() => '');
        data = { success: response.ok, message: text };
    }

    if (!response.ok) {
        const errMsg = (data && (data.error || data.message)) || `Erro HTTP ${response.status}`;
        const err = new Error(errMsg);
        err.status = response.status;
        err.data = data;
        throw err;
    }

    return data;
}
