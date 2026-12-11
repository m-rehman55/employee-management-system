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
                `Move ${itemName} to the Recycle Bin? Administrators can review and restore deleted records.`;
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

    // 5. Real-Time Live Clock on Dashboard
    const liveClockEl = document.getElementById('live-clock');
    if (liveClockEl) {
        const updateClock = function () {
            const now = new Date();
            const datePart = now.toLocaleDateString('en-US', {
                weekday: 'long', month: 'short', day: 'numeric', year: 'numeric'
            });
            const timePart = now.toLocaleTimeString('en-US', {
                hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: true
            });
            liveClockEl.innerHTML = `${datePart} &bull; ${timePart}`;
        };
        updateClock();
        setInterval(updateClock, 1000);
    }

    // 6. Global Real-Time Search Bar (Top Navbar)
    const globalSearchInput = document.getElementById('global-search-input');
    const globalSearchResults = document.getElementById('global-search-results');
    if (globalSearchInput && globalSearchResults) {
        let searchTimer = null;

        document.addEventListener('keydown', function (e) {
            if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
                e.preventDefault();
                globalSearchInput.focus();
            }
        });

        globalSearchInput.addEventListener('input', function () {
            const q = this.value.trim();
            clearTimeout(searchTimer);
            if (q.length < 2) {
                globalSearchResults.style.display = 'none';
                globalSearchResults.innerHTML = '';
                return;
            }
            searchTimer = setTimeout(function () {
                fetch('/api/search?q=' + encodeURIComponent(q), {
                    headers: { 'Accept': 'application/json' }
                })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    const items = data.results || [];
                    if (items.length === 0) {
                        globalSearchResults.innerHTML = '<div class="text-muted small p-2 text-center">No matching records found.</div>';
                    } else {
                        globalSearchResults.innerHTML = items.map(function (it) {
                            return `<a href="${it.url}" class="dropdown-item rounded py-2 d-flex align-items-start gap-2">
                                <i class="bi ${it.icon} text-primary mt-1"></i>
                                <div class="overflow-hidden">
                                    <div class="fw-semibold text-truncate">${it.title} <span class="badge bg-light text-secondary border ms-1" style="font-size:0.65rem;">${it.category}</span></div>
                                    <div class="small text-muted text-truncate">${it.subtitle}</div>
                                </div>
                            </a>`;
                        }).join('');
                    }
                    globalSearchResults.style.display = 'block';
                })
                .catch(function () {
                    globalSearchResults.style.display = 'none';
                });
            }, 220);
        });

        document.addEventListener('click', function (e) {
            if (!globalSearchInput.contains(e.target) && !globalSearchResults.contains(e.target)) {
                globalSearchResults.style.display = 'none';
            }
        });
    }

    // 7. Real-Time Table Live Filter (for [data-live-search] AND list page search inputs)
    document.querySelectorAll('[data-live-search]').forEach(function (input) {
        const selector = input.getAttribute('data-live-search');
        input.addEventListener('input', function () {
            const term = this.value.trim().toLowerCase();
            document.querySelectorAll(selector + ' tbody tr').forEach(function (row) {
                if (row.querySelector('td[colspan]')) return;
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(term) ? '' : 'none';
            });
        });
    });

    // Auto-enable real-time filtering on standard list-page search inputs
    document.querySelectorAll('form input[name="search"]').forEach(function (input) {
        input.addEventListener('input', function () {
            const term = this.value.trim().toLowerCase();
            const table = document.querySelector('.table tbody');
            if (!table) return;
            table.querySelectorAll('tr').forEach(function (row) {
                if (row.querySelector('td[colspan]')) return;
                const text = row.textContent.toLowerCase();
                row.style.display = text.includes(term) ? '' : 'none';
            });
        });
    });
});
