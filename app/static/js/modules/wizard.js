/**
 * Wizard de 4 Passos por Espaço de Celebração (data-space-slug aware).
 * Persiste o passo ativo em POST /api/steps/active + localStorage + URL hash.
 */

import { renderIcon } from './icons.js';
import { soundFx } from './sound.js';
import { apiFetch } from './utils.js';

let globalUpdateStep = null;
let globalCurrentStep = 1;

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
    const stepItems = wizardRoot.querySelectorAll('.step-item');
    const stepCards = wizardRoot.querySelectorAll('.step-card');
    const progressBar = document.getElementById('steps-progress-bar');
    const totalSteps = 4;

    if (!stepItems.length || !stepCards.length) return;

    function isTerminalEnabled() {
        const step3Nav = document.getElementById('step-item-3');
        if (!step3Nav) return false;
        return !step3Nav.classList.contains('hidden');
    }

    function getInitialStep() {
        const hashMatch = window.location.hash.match(/#step-(\d+)/);
        if (hashMatch) {
            const parsed = parseInt(hashMatch[1], 10);
            if (parsed >= 1 && parsed <= totalSteps) return parsed;
        }

        const saved = localStorage.getItem(storageKey);
        if (saved) {
            const parsed = parseInt(saved, 10);
            if (parsed >= 1 && parsed <= totalSteps) return parsed;
        }

        const serverStep = parseInt(wizardRoot.getAttribute('data-active-step') || '1', 10);
        if (serverStep >= 1 && serverStep <= totalSteps) return serverStep;

        return 1;
    }

    function updateStep(stepNumber, persistServer = true) {
        if (stepNumber < 1 || stepNumber > totalSteps) return;

        const terminalOn = isTerminalEnabled();
        if (!terminalOn && stepNumber === 3) {
            stepNumber = 4;
        }

        globalCurrentStep = stepNumber;

        localStorage.setItem(storageKey, String(stepNumber));
        if (window.history && window.history.replaceState) {
            window.history.replaceState(null, '', `#step-${stepNumber}`);
        }

        if (persistServer) {
            apiFetch('/api/steps/active', {
                method: 'POST',
                json: { step: stepNumber, space_slug: spaceSlug }
            }).catch(() => {});
        }

        stepCards.forEach((card) => {
            const cardStep = parseInt(card.getAttribute('data-step'), 10);
            card.classList.toggle('active', cardStep === globalCurrentStep);
        });

        const visibleItems = Array.from(stepItems).filter((item) => {
            const itemStep = parseInt(item.getAttribute('data-step-target'), 10);
            return terminalOn || itemStep !== 3;
        });

        const activeVisibleIdx = visibleItems.findIndex(
            (item) => parseInt(item.getAttribute('data-step-target'), 10) === globalCurrentStep
        );

        if (progressBar) {
            const pct =
                visibleItems.length > 1 && activeVisibleIdx >= 0
                    ? (activeVisibleIdx / (visibleItems.length - 1)) * 100
                    : 0;
            progressBar.style.width = `${pct}%`;
        }

        stepItems.forEach((item) => {
            const itemStep = parseInt(item.getAttribute('data-step-target'), 10);
            const badge = item.querySelector('.step-badge');

            if (!terminalOn && itemStep === 3) {
                item.classList.add('hidden');
                return;
            }
            item.classList.remove('hidden');

            const visibleIdx = visibleItems.indexOf(item);
            const displayNum = visibleIdx + 1;

            item.classList.remove('active', 'completed');
            if (itemStep < globalCurrentStep) {
                item.classList.add('completed');
                if (badge) badge.innerHTML = renderIcon('check', 14);
            } else if (itemStep === globalCurrentStep) {
                item.classList.add('active');
                if (badge) badge.textContent = String(displayNum);
            } else if (badge) {
                badge.textContent = String(displayNum);
            }
        });
    }

    globalUpdateStep = updateStep;

    stepItems.forEach((item) => {
        item.addEventListener('click', () => {
            const target = parseInt(item.getAttribute('data-step-target'), 10);
            soundFx.playBeep();
            updateStep(target, true);
        });
    });

    wizardRoot.querySelectorAll('.btn-next-step').forEach((btn) => {
        btn.addEventListener('click', () => {
            soundFx.playBeep();
            let next = globalCurrentStep + 1;
            if (!isTerminalEnabled() && next === 3) next = 4;
            updateStep(next, true);
        });
    });

    wizardRoot.querySelectorAll('.btn-prev-step').forEach((btn) => {
        btn.addEventListener('click', () => {
            soundFx.playBeep();
            let prev = globalCurrentStep - 1;
            if (!isTerminalEnabled() && prev === 3) prev = 2;
            updateStep(prev, true);
        });
    });

    window.addEventListener('hashchange', () => {
        updateStep(getInitialStep(), false);
    });

    updateStep(getInitialStep(), false);
}
