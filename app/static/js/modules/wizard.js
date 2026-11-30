/**
 * Navegação por seções do Espaço de Celebração via Sidebar e Abas (Boas-vindas, Mensagem e Mural).
 * Persiste a seção ativa em POST /api/steps/active + localStorage + URL hash.
 */

import { soundFx } from './sound.js';
import { apiFetch } from './utils.js';

let globalUpdateStep = null;
let globalCurrentStep = 1;
const VALID_SECTIONS = new Set([1, 2, 4]);

function normalizeSection(rawStep) {
    const parsed = parseInt(rawStep, 10);
    if (parsed === 3) return 1;
    if (VALID_SECTIONS.has(parsed)) return parsed;
    return 1;
}

export function syncWizardState(step) {
    if (typeof globalUpdateStep === 'function') {
        globalUpdateStep(step !== undefined ? step : globalCurrentStep, false);
    }
}

export function initWizard() {
    const wizardRoot = document.getElementById('celebration-wizard');
    if (!wizardRoot) return;

    const spaceSlug = wizardRoot.getAttribute('data-space-slug') || 'default';
    const storageKey = `elos_active_step_${spaceSlug}`;
    const sectionTriggers = document.querySelectorAll('[data-step-target]');
    const stepCards = wizardRoot.querySelectorAll('.step-card');

    if (!stepCards.length) return;

    function getInitialStep() {
        const hashMatch = window.location.hash.match(/#step-(\d+)/);
        if (hashMatch) {
            return normalizeSection(hashMatch[1]);
        }

        const saved = localStorage.getItem(storageKey);
        if (saved) {
            return normalizeSection(saved);
        }

        const serverStep = wizardRoot.getAttribute('data-active-step') || '1';
        return normalizeSection(serverStep);
    }

    function updateStep(stepNumber, persistServer = true) {
        const normalized = normalizeSection(stepNumber);
        globalCurrentStep = normalized;

        localStorage.setItem(storageKey, String(normalized));
        if (window.history && window.history.replaceState) {
            window.history.replaceState(null, '', `#step-${normalized}`);
        }

        if (persistServer) {
            apiFetch('/api/steps/active', {
                method: 'POST',
                json: { step: normalized, space_slug: spaceSlug }
            }).catch(() => {});
        }

        stepCards.forEach((card) => {
            const cardStep = parseInt(card.getAttribute('data-step'), 10);
            card.classList.toggle('active', cardStep === normalized);
        });

        sectionTriggers.forEach((item) => {
            const itemStep = parseInt(item.getAttribute('data-step-target'), 10);
            item.classList.toggle('active', itemStep === normalized);
        });
    }

    globalUpdateStep = updateStep;

    sectionTriggers.forEach((item) => {
        item.addEventListener('click', () => {
            const target = parseInt(item.getAttribute('data-step-target'), 10);
            soundFx.playBeep();
            updateStep(target, true);
        });
    });

    window.addEventListener('hashchange', () => {
        updateStep(getInitialStep(), false);
    });

    updateStep(getInitialStep(), false);
}
