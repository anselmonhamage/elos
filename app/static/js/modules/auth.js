/**
 * Autenticação e Gestão de Perfil:
 * - POST /login
 * - POST /register
 * - POST /profile/update
 * - POST /profile/password
 * - POST /profile/delete
 */

import { closeModal } from './modals.js';
import { apiFetch, showToast } from './utils.js';

export function initAuthForms() {
    // 1. Login Form
    const loginForm = document.getElementById('login-form');
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = loginForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/login', {
                    method: 'POST',
                    body: new FormData(loginForm)
                });
                if (data.success) {
                    showToast(data.message || 'Login realizado com sucesso!', 'success');
                    setTimeout(() => window.location.reload(), 500);
                } else {
                    showToast(data.error || 'Erro ao realizar login.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao realizar login.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 2. Register Form
    const registerForm = document.getElementById('register-form');
    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = registerForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/register', {
                    method: 'POST',
                    body: new FormData(registerForm)
                });
                if (data.success) {
                    showToast(data.message || 'Conta criada com sucesso!', 'success');
                    setTimeout(() => window.location.reload(), 550);
                } else {
                    showToast(data.error || 'Erro ao criar conta.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao criar conta.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 3. Profile Update Form
    const profileForm = document.getElementById('profile-form');
    if (profileForm) {
        const fileInput = document.getElementById('profile-image-input');
        if (fileInput) {
            fileInput.addEventListener('change', () => {
                const file = fileInput.files && fileInput.files[0];
                if (!file) return;
                const reader = new FileReader();
                reader.onload = (evt) => {
                    const preview = document.getElementById('profile-avatar-preview');
                    if (!preview) return;
                    if (preview.tagName === 'IMG') {
                        preview.src = evt.target.result;
                    } else {
                        const img = document.createElement('img');
                        img.id = 'profile-avatar-preview';
                        img.className = 'avatar-circle avatar-md';
                        img.style.width = '58px';
                        img.style.height = '58px';
                        img.alt = 'Pré-visualização do avatar';
                        img.src = evt.target.result;
                        preview.replaceWith(img);
                    }
                };
                reader.readAsDataURL(file);
            });
        }

        profileForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = profileForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/profile/update', {
                    method: 'POST',
                    body: new FormData(profileForm)
                });
                if (data.success) {
                    showToast(data.message || 'Perfil atualizado com sucesso!', 'success');

                    const updatedUser = data.user || data;
                    const nameHeader = document.getElementById('header-user-name');
                    if (nameHeader && updatedUser.name) {
                        nameHeader.textContent = updatedUser.name;
                    }

                    if (updatedUser.profile_image) {
                        const avatarHeader = document.getElementById('header-user-avatar');
                        if (avatarHeader) {
                            if (avatarHeader.tagName === 'IMG') {
                                avatarHeader.src = updatedUser.profile_image;
                            } else {
                                const img = document.createElement('img');
                                img.id = 'header-user-avatar';
                                img.className = 'user-avatar-sm';
                                img.alt = updatedUser.name || 'Avatar';
                                img.src = updatedUser.profile_image;
                                avatarHeader.replaceWith(img);
                            }
                        }
                    }

                    closeModal(document.getElementById('profile-modal'));
                    setTimeout(() => {
                        if (updatedUser.username && window.location.pathname.startsWith('/@')) {
                            window.location.href = `/@${encodeURIComponent(updatedUser.username)}`;
                        } else {
                            window.location.reload();
                        }
                    }, 500);
                } else {
                    showToast(data.error || 'Erro ao atualizar perfil.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao atualizar perfil.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 4. Change Password Form
    const changePwdForm = document.getElementById('change-password-form');
    if (changePwdForm) {
        changePwdForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const btn = changePwdForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/profile/password', {
                    method: 'POST',
                    body: new FormData(changePwdForm)
                });
                if (data.success) {
                    showToast(data.message || 'Senha atualizada com sucesso!', 'success');
                    changePwdForm.reset();
                } else {
                    showToast(data.error || 'Erro ao alterar senha.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao alterar senha.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }

    // 5. Delete Account Form
    const deleteAccountForm = document.getElementById('delete-account-form');
    if (deleteAccountForm) {
        deleteAccountForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            const confirmed = window.confirm(
                'Tem certeza absoluta de que deseja eliminar sua conta? Todos os seus espaços e publicações serão removidos permanentemente.'
            );
            if (!confirmed) return;

            const btn = deleteAccountForm.querySelector('button[type="submit"]');
            if (btn) btn.disabled = true;
            try {
                const data = await apiFetch('/profile/delete', {
                    method: 'POST',
                    body: new FormData(deleteAccountForm)
                });
                if (data.success) {
                    showToast(data.message || 'Conta eliminada com sucesso.', 'success');
                    setTimeout(() => {
                        window.location.href = '/';
                    }, 600);
                } else {
                    showToast(data.error || 'Erro ao eliminar conta.', 'error');
                }
            } catch (err) {
                showToast(err.message || 'Erro ao eliminar conta.', 'error');
            } finally {
                if (btn) btn.disabled = false;
            }
        });
    }
}
