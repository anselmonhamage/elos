/**
 * Terminal Dev Interativo do Passo 3:
 * - POST /api/spaces/<slug>/terminal (envia invite_token se presente)
 * - Histórico com ArrowUp / ArrowDown
 * - Atalhos clicáveis (.terminal-chip)
 * - Disparo de confetes no comando `secret`
 */

import { soundFx, triggerConfetti } from './sound.js';
import { apiFetch } from './utils.js';

export function initTerminal() {
    const terminalInput = document.getElementById('terminal-input');
    const terminalLogs = document.getElementById('terminal-logs');
    const terminalWindow = document.querySelector('.terminal-window');
    const wizardRoot = document.getElementById('celebration-wizard');

    if (!terminalInput || !terminalLogs || !terminalWindow) return;

    const spaceSlug =
        terminalWindow.getAttribute('data-space-slug') ||
        (wizardRoot ? wizardRoot.getAttribute('data-space-slug') : '');
    const promptText = terminalWindow.getAttribute('data-prompt') || 'dev@elos:~$';
    const inviteToken = wizardRoot ? wizardRoot.getAttribute('data-invite-token') || '' : '';

    const history = [];
    let historyCursor = -1;

    function appendLog(text, cssClass) {
        const line = document.createElement('div');
        line.className = `terminal-log-line ${cssClass}`;
        line.textContent = text;
        terminalLogs.appendChild(line);
        terminalLogs.scrollTop = terminalLogs.scrollHeight;
    }

    async function runCommand(rawCmd) {
        const cmd = String(rawCmd || '').trim();
        if (!cmd) return;

        soundFx.playBeep();
        history.push(cmd);
        historyCursor = history.length;

        if (cmd.toLowerCase() === 'clear') {
            terminalLogs.innerHTML = '';
            return;
        }

        appendLog(`${promptText} ${cmd}`, 'user-cmd');

        try {
            const payload = { command: cmd };
            if (inviteToken) payload.invite_token = inviteToken;

            const data = await apiFetch(`/api/spaces/${encodeURIComponent(spaceSlug)}/terminal`, {
                method: 'POST',
                json: payload
            });

            if (data.clear) {
                terminalLogs.innerHTML = '';
                return;
            }

            const output = data.response ?? data.output ?? data.message ?? '';
            if (output) {
                appendLog(output, 'out-cmd');
            }

            if (data.confetti || data.trigger_confetti || cmd.toLowerCase() === 'secret') {
                triggerConfetti();
            }
        } catch (err) {
            appendLog(err.message || 'Erro ao executar comando no terminal.', 'out-cmd');
        }
    }

    terminalInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter') {
            e.preventDefault();
            const val = terminalInput.value;
            terminalInput.value = '';
            runCommand(val);
        } else if (e.key === 'ArrowUp') {
            if (!history.length) return;
            e.preventDefault();
            historyCursor = Math.max(0, historyCursor - 1);
            terminalInput.value = history[historyCursor] || '';
        } else if (e.key === 'ArrowDown') {
            if (!history.length) return;
            e.preventDefault();
            historyCursor = Math.min(history.length, historyCursor + 1);
            terminalInput.value = history[historyCursor] || '';
        }
    });

    document.querySelectorAll('.terminal-chip').forEach((chip) => {
        chip.addEventListener('click', () => {
            const cmd = chip.getAttribute('data-term-cmd');
            if (cmd) {
                runCommand(cmd);
                terminalInput.focus();
            }
        });
    });

    // Foco suave ao clicar na caixa do terminal
    terminalWindow.addEventListener('click', (e) => {
        if (!e.target.closest('button')) {
            terminalInput.focus();
        }
    });
}
