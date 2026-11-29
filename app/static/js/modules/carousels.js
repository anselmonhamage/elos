/**
 * Carrosséis Horizontais estilo Instagram (Galeria de Boas-vindas & Mural de Recados)
 * com contador 1/N e setas glassmórficas com auto-hide em inatividade.
 */

function bindAutoHideActivity(container, timeoutMs = 2500) {
    if (!container || container.dataset.activityBound === 'true') return;
    container.dataset.activityBound = 'true';
    let timer = null;

    const activate = () => {
        container.classList.add('user-active');
        if (timer) clearTimeout(timer);
        timer = setTimeout(() => {
            container.classList.remove('user-active');
        }, timeoutMs);
    };

    ['scroll', 'touchstart', 'touchmove', 'mousemove', 'click'].forEach((evt) => {
        container.addEventListener(evt, activate, { passive: true });
    });
}

export function updateWelcomeCarouselCounter() {
    const track = document.getElementById('welcome-carousel-track');
    const badge = document.getElementById('welcome-counter-badge');
    const currSpan = document.getElementById('welcome-curr-idx');
    const totalSpan = document.getElementById('welcome-total-idx');
    const prevBtn = document.getElementById('welcome-prev-arrow');
    const nextBtn = document.getElementById('welcome-next-arrow');

    if (!track) return;
    const slides = track.querySelectorAll('.insta-carousel-slide');
    const total = slides.length;

    if (badge) badge.classList.toggle('hidden', total === 0);
    if (prevBtn) prevBtn.classList.toggle('hidden', total <= 1);
    if (nextBtn) nextBtn.classList.toggle('hidden', total <= 1);

    if (totalSpan) totalSpan.textContent = String(total);
    if (total === 0) {
        if (currSpan) currSpan.textContent = '0';
        return;
    }

    const slideWidth = slides[0].clientWidth || track.clientWidth;
    const idx = slideWidth > 0 ? Math.round(track.scrollLeft / slideWidth) + 1 : 1;
    if (currSpan) currSpan.textContent = String(Math.min(Math.max(idx, 1), total));
}

export function initWelcomeCarousel() {
    const track = document.getElementById('welcome-carousel-track');
    const box = document.getElementById('welcome-insta-carousel');
    const prevBtn = document.getElementById('welcome-prev-arrow');
    const nextBtn = document.getElementById('welcome-next-arrow');

    if (!track) return;
    if (box) bindAutoHideActivity(box);

    track.addEventListener('scroll', updateWelcomeCarouselCounter, { passive: true });

    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            track.scrollBy({ left: -(track.clientWidth || 320), behavior: 'smooth' });
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            track.scrollBy({ left: track.clientWidth || 320, behavior: 'smooth' });
        });
    }

    updateWelcomeCarouselCounter();
}

export function updateMuralCarouselCounter() {
    const list = document.getElementById('wishes-list');
    const badge = document.getElementById('mural-counter-badge');
    const currSpan = document.getElementById('mural-curr-idx');
    const totalSpan = document.getElementById('mural-total-idx');
    const prevBtn = document.getElementById('mural-prev-arrow');
    const nextBtn = document.getElementById('mural-next-arrow');
    const emptyState = document.getElementById('mural-empty-state');

    if (!list) return;
    const cards = list.querySelectorAll('.wish-scroll-card');
    const total = cards.length;

    if (badge) badge.classList.toggle('hidden', total === 0);
    if (prevBtn) prevBtn.classList.toggle('hidden', total <= 1);
    if (nextBtn) nextBtn.classList.toggle('hidden', total <= 1);
    if (emptyState) emptyState.classList.toggle('hidden', total > 0);

    if (totalSpan) totalSpan.textContent = String(total);
    if (total === 0) {
        if (currSpan) currSpan.textContent = '0';
        return;
    }

    const cardWidth = list.clientWidth;
    const idx = cardWidth > 0 ? Math.round(list.scrollLeft / cardWidth) + 1 : 1;
    if (currSpan) currSpan.textContent = String(Math.min(Math.max(idx, 1), total));
}

export function initMuralCarousel() {
    const list = document.getElementById('wishes-list');
    const container = document.getElementById('mural-scroll-container');
    const prevBtn = document.getElementById('mural-prev-arrow');
    const nextBtn = document.getElementById('mural-next-arrow');

    if (!list) return;
    if (container) bindAutoHideActivity(container);

    list.addEventListener('scroll', updateMuralCarouselCounter, { passive: true });

    if (prevBtn) {
        prevBtn.addEventListener('click', () => {
            list.scrollBy({ left: -(list.clientWidth || 320), behavior: 'smooth' });
        });
    }

    if (nextBtn) {
        nextBtn.addEventListener('click', () => {
            list.scrollBy({ left: list.clientWidth || 320, behavior: 'smooth' });
        });
    }

    updateMuralCarouselCounter();
}

export function initInstagramCarousels() {
    initWelcomeCarousel();
    initMuralCarousel();
}
