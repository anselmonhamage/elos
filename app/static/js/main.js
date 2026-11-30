/**
 * Ponto de entrada ES6+ da interface Elos.
 * Inicializa todos os módulos com segurança em qualquer página da plataforma.
 */

import { initAdmin } from './modules/admin.js';
import { initAuthForms } from './modules/auth.js';
import { initInstagramCarousels } from './modules/carousels.js';
import { initCommunity } from './modules/community.js';
import { initHeader } from './modules/header.js';
import { initLanguageSwitcher } from './modules/i18n.js';
import { initInteractions } from './modules/interactions.js';
import { initModals } from './modules/modals.js';
import { initNotifications } from './modules/notifications.js';
import { initSocial } from './modules/social.js';
import { initSpaces } from './modules/spaces.js';
import { initTerminal } from './modules/terminal.js';
import { initTheme } from './modules/theme.js';
import { initWizard } from './modules/wizard.js';

document.addEventListener('DOMContentLoaded', () => {
    initTheme();
    initLanguageSwitcher();
    initHeader();
    initModals();
    initInteractions();
    initAuthForms();
    initWizard();
    initInstagramCarousels();
    initTerminal();
    initSpaces();
    initSocial();
    initCommunity();
    initNotifications();
    initAdmin();
});
