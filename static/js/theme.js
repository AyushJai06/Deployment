(function () {
    var STORAGE_KEY = 'onstore-theme';

    function getTheme() {
        try {
            return localStorage.getItem(STORAGE_KEY) === 'dark' ? 'dark' : 'light';
        } catch (e) {
            return 'light';
        }
    }

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        var btn = document.getElementById('theme-toggle');
        var icon = document.getElementById('theme-icon');
        var label = document.getElementById('theme-label');
        if (btn && icon && label) {
            if (theme === 'dark') {
                icon.className = 'bi bi-sun-fill';
                label.textContent = 'Light';
                btn.setAttribute('aria-pressed', 'true');
            } else {
                icon.className = 'bi bi-moon-stars-fill';
                label.textContent = 'Dark';
                btn.setAttribute('aria-pressed', 'false');
            }
        }
    }

    document.addEventListener('DOMContentLoaded', function () {
        applyTheme(getTheme());
        var btn = document.getElementById('theme-toggle');
        if (btn) {
            btn.addEventListener('click', function () {
                var nextTheme = getTheme() === 'dark' ? 'light' : 'dark';
                try {
                    localStorage.setItem(STORAGE_KEY, nextTheme);
                } catch (e) {}
                applyTheme(nextTheme);
            });
        }
    });
})();
