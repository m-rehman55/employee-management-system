/**
 * static/js/main.js - Apex Enterprise Employee Management System (EMS)
 * High-performance client interactions:
 * - CSRF token injection
 * - Instant zero-flicker theme toggle with server cookie synchronization
 * - Confirmation dialogs for irreversible mutations
 * - Flash alert auto-dismissal
 */

document.addEventListener('DOMContentLoaded', function () {
    // 1. Auto-inject server-issued CSRF token into all mutation forms
    const csrfMeta = document.querySelector('meta[name="csrf-token"]');
    if (csrfMeta && csrfMeta.content) {
        document.querySelectorAll('form').forEach(function (form) {
            const method = (form.getAttribute('method') || 'GET').toUpperCase();
            if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) && !form.querySelector('[name="_csrf_token"]')) {
                const input = document.createElement('input');
                input.type = 'hidden';
                input.name = '_csrf_token';
                input.value = csrfMeta.content;
                form.appendChild(input);
            }
        });
    }

    // 2. Auto-dismiss flash notification alerts after 5 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            const bsAlert = bootstrap.Alert.getOrCreateInstance(alert);
            if (bsAlert) {
                bsAlert.close();
            }
        }, 5000);
    });

    // 3. Safe Delete Confirmation Handler
    const deleteButtons = document.querySelectorAll('[data-confirm-delete]');
    deleteButtons.forEach(function (button) {
        button.addEventListener('click', function (e) {
            const itemName = button.getAttribute('data-item-name') || 'this record';
            const message = button.getAttribute('data-confirm-message') ||
                `Are you sure you want to permanently delete ${itemName}? This action cannot be undone.`;
            if (!confirm(message)) {
                e.preventDefault();
            }
        });
    });

    // 4. Instant Zero-Flicker Theme Engine
    const themeButtons = document.querySelectorAll('#theme-toggle-btn, #theme-toggle-btn-auth, [data-theme-toggle]');
    const systemTheme = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

    function isCurrentlyDark() {
        return document.documentElement.classList.contains('theme-dark') ||
               document.body.classList.contains('theme-dark');
    }

    function renderThemeButtons(dark) {
        themeButtons.forEach(function (btn) {
            const icon = btn.querySelector('i');
            const text = btn.querySelector('span');
            if (icon) {
                icon.className = dark ? 'bi bi-sun-fill text-warning' : 'bi bi-moon-stars-fill';
            }
            if (text) {
                text.textContent = dark ? 'Light' : 'Dark';
            }
            btn.setAttribute('aria-label', dark ? 'Switch to light theme' : 'Switch to dark theme');
        });
    }

    function applyTheme(themeName) {
        const dark = (themeName === 'dark');
        if (dark) {
            document.documentElement.classList.add('theme-dark');
            document.documentElement.classList.remove('theme-light');
            document.body.classList.add('theme-dark');
            document.body.classList.remove('theme-light', 'theme-auto');
        } else {
            document.documentElement.classList.remove('theme-dark');
            document.documentElement.classList.add('theme-light');
            document.body.classList.remove('theme-dark', 'theme-auto');
            document.body.classList.add('theme-light');
        }

        // 1. Synchronize localStorage for instant client hydration
        try {
            localStorage.setItem('app_theme', themeName);
        } catch (e) {}

        // 2. Synchronize direct cookie for subsequent page renders
        document.cookie = 'app_theme=' + themeName + '; path=/; max-age=' + (365 * 24 * 60 * 60) + '; SameSite=Lax';

        // 3. Synchronize server session in background with explicit target theme
        try {
            fetch('/toggle-theme?theme=' + encodeURIComponent(themeName), {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest',
                    'Accept': 'application/json'
                }
            }).catch(function (err) {
                console.debug('Background theme sync status:', err);
            });
        } catch (e) {
            // Ignore offline errors
        }

        renderThemeButtons(dark);
    }

    // Enforce initial DOM consistency with saved theme on mount
    let initialSaved = null;
    try { initialSaved = localStorage.getItem('app_theme'); } catch (e) {}
    if (!initialSaved) {
        const cMatch = document.cookie.match(/(?:^|; )app_theme=([^;]*)/);
        initialSaved = cMatch ? decodeURIComponent(cMatch[1]) : null;
    }
    if (initialSaved === 'light') {
        document.documentElement.classList.remove('theme-dark');
        document.documentElement.classList.add('theme-light');
        document.body.classList.remove('theme-dark', 'theme-auto');
        document.body.classList.add('theme-light');
    } else if (initialSaved === 'dark') {
        document.documentElement.classList.add('theme-dark');
        document.documentElement.classList.remove('theme-light');
        document.body.classList.add('theme-dark');
        document.body.classList.remove('theme-light', 'theme-auto');
    }

    // Initialize toggle button state on mount
    renderThemeButtons(isCurrentlyDark());

    // Bind click events on all theme toggles
    themeButtons.forEach(function (btn) {
        btn.addEventListener('click', function (e) {
            e.preventDefault();
            const nextTheme = isCurrentlyDark() ? 'light' : 'dark';
            applyTheme(nextTheme);
        });
    });

    // Listen for OS scheme adjustments only if user hasn't explicitly set a preference
    if (systemTheme && systemTheme.addEventListener) {
        systemTheme.addEventListener('change', function (event) {
            const hasLocal = localStorage.getItem('app_theme');
            const hasCookie = document.cookie.includes('app_theme=');
            if (!hasLocal && !hasCookie) {
                applyTheme(event.matches ? 'dark' : 'light');
            }
        });
    }
});
