/**
 * Interações assinatura do Elos:
 * - Botão de Confetes com cooldown (3 cliques em 6s + rotação 360deg)
 * - Toggle de Som (Web Audio API)
 * - Copiar Mensagem Especial & Enviar Abraço Virtual
 * - Copiar blocos de código (.btn-copy-code) e links de celebração (.btn-share-space)
 */

import { t } from './i18n.js';
import { soundFx, triggerConfetti } from './sound.js';
import { copyToClipboard, showToast } from './utils.js';

export function initInteractions() {
    // 1. Confetti Button with 3-click / 6s cooldown & 360deg spin
    const confettiBtn = document.getElementById('confetti-btn');
    let confettiClicks = [];

    if (confettiBtn) {
        confettiBtn.addEventListener('click', () => {
            const now = Date.now();
            confettiClicks = confettiClicks.filter((t) => now - t < 6000);

            if (confettiClicks.length >= 3) {
                showToast('Muitos confetes! Aguarde um instante para soltar mais...');
                confettiBtn.disabled = true;
                confettiBtn.classList.add('cooldown-active');

                setTimeout(() => {
                    confettiBtn.disabled = false;
                    confettiBtn.classList.remove('cooldown-active');
                }, 3000);
                return;
            }

            confettiClicks.push(now);
            triggerConfetti();
        });
    }

    // 2. Audio Toggle Button
    const audioToggleBtn = document.getElementById('audio-toggle-btn');
    const soundText = document.getElementById('sound-btn-text');
    const soundIconOn = document.getElementById('sound-icon-on');
    const soundIconOff = document.getElementById('sound-icon-off');

    if (audioToggleBtn) {
        audioToggleBtn.addEventListener('click', () => {
            soundFx.enabled = !soundFx.enabled;
            if (soundText) {
                soundText.textContent = soundFx.enabled
                    ? t('js.sound_on', 'Som: LIGADO')
                    : t('js.sound_off', 'Som: MUDO');
            }
            if (soundIconOn) soundIconOn.classList.toggle('hidden', !soundFx.enabled);
            if (soundIconOff) soundIconOff.classList.toggle('hidden', soundFx.enabled);
            if (soundFx.enabled) soundFx.playBeep();
        });
    }

    // 3. Copy Special Message (Step 2)
    const copySpecialBtn = document.getElementById('copy-text-btn');
    if (copySpecialBtn) {
        copySpecialBtn.addEventListener('click', () => {
            const container = document.getElementById('special-content-display');
            const text = container ? container.innerText.trim() : 'Parabéns!';
            copyToClipboard(text, 'Mensagem especial copiada!');
        });
    }

    // 4. Virtual Hug + Confetti (Step 2)
    const hugBtn = document.getElementById('hug-btn');
    if (hugBtn) {
        hugBtn.addEventListener('click', () => {
            triggerConfetti();
            showToast(t('js.hug_sent', 'Abraço virtual enviado com carinho!'), 'success');
        });
    }

    // 5. Delegated Copy Code Snippet & Share Space Link
    document.addEventListener('click', (e) => {
        const copyCodeBtn = e.target.closest('.btn-copy-code');
        if (copyCodeBtn) {
            const block = copyCodeBtn.closest('.code-snippet-block');
            const codeEl = block ? block.querySelector('code') : null;
            if (codeEl) {
                copyToClipboard(codeEl.textContent || '', t('js.copied', 'Copiado para a área de transferência!'));
            }
            return;
        }

        const shareBtn = e.target.closest('.btn-share-space');
        if (shareBtn) {
            const sharePath = shareBtn.getAttribute('data-share-path') || window.location.pathname;
            const fullUrl = new URL(sharePath, window.location.origin).toString();
            copyToClipboard(fullUrl, 'Link da celebração copiado!');
        }
    });

    // 6. Profile Page Tabs (Celebrações / Publicações Dev)
    const profileTabBtns = document.querySelectorAll('.profile-tab-btn');
    if (profileTabBtns.length) {
        profileTabBtns.forEach((btn) => {
            btn.addEventListener('click', () => {
                const target = btn.getAttribute('data-profile-tab');
                profileTabBtns.forEach((b) => {
                    const active = b === btn;
                    b.classList.toggle('active', active);
                    b.setAttribute('aria-selected', active ? 'true' : 'false');
                });
                document.querySelectorAll('.profile-tab-panel').forEach((panel) => {
                    panel.classList.toggle('hidden', panel.id !== `profile-tab-${target}`);
                });
            });
        });
    }
}
