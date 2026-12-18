(function () {
    document.addEventListener('DOMContentLoaded', function () {
        var track = document.getElementById('product-slider');
        var prevBtn = document.getElementById('slider-prev');
        var nextBtn = document.getElementById('slider-next');
        var dotsWrap = document.getElementById('slider-dots');

        if (!track || !prevBtn || !nextBtn) {
            return;
        }

        function colsPerSlide() {
            return window.innerWidth <= 560 ? 1 : 2;
        }

        function itemsPerSlide() {
            return window.innerWidth <= 560 ? 1 : 4;
        }

        function getCardStep() {
            var card = track.querySelector('.product-card');
            if (!card) return track.clientWidth;
            var style = window.getComputedStyle(track);
            var gap = parseFloat(style.columnGap || style.gap || '26') || 26;
            return (card.getBoundingClientRect().width + gap) * colsPerSlide();
        }

        function pageCount() {
            var total = track.querySelectorAll('.product-card').length;
            return Math.max(1, Math.ceil(total / itemsPerSlide()));
        }

        function currentPage() {
            var step = getCardStep();
            if (!step) return 0;
            var maxScroll = track.scrollWidth - track.clientWidth;
            if (maxScroll <= 4) return 0;
            if (track.scrollLeft >= maxScroll - 4) return pageCount() - 1;
            return Math.round(track.scrollLeft / step);
        }

        function renderDots() {
            if (!dotsWrap) return;
            var pages = pageCount();
            var active = currentPage();
            dotsWrap.textContent = '';
            if (pages <= 1) {
                prevBtn.disabled = true;
                nextBtn.disabled = true;
                return;
            }
            for (var i = 0; i < pages; i++) {
                (function (pageIdx) {
                    var dot = document.createElement('button');
                    dot.type = 'button';
                    dot.className = 'slider-dot' + (pageIdx === active ? ' active' : '');
                    dot.setAttribute('aria-label', 'Slide ' + (pageIdx + 1));
                    dot.addEventListener('click', function () {
                        track.scrollTo({ left: pageIdx * getCardStep(), behavior: 'smooth' });
                    });
                    dotsWrap.appendChild(dot);
                })(i);
            }
            updateButtons();
        }

        function updateButtons() {
            var maxScroll = track.scrollWidth - track.clientWidth;
            prevBtn.disabled = track.scrollLeft <= 4;
            nextBtn.disabled = track.scrollLeft >= maxScroll - 4;
            if (dotsWrap) {
                var active = currentPage();
                var dots = dotsWrap.querySelectorAll('.slider-dot');
                dots.forEach(function (dot, idx) {
                    dot.classList.toggle('active', idx === active);
                });
            }
        }

        prevBtn.addEventListener('click', function () {
            track.scrollBy({ left: -getCardStep(), behavior: 'smooth' });
        });

        nextBtn.addEventListener('click', function () {
            track.scrollBy({ left: getCardStep(), behavior: 'smooth' });
        });

        track.addEventListener('scroll', updateButtons, { passive: true });
        window.addEventListener('resize', renderDots);
        renderDots();
    });
})();
