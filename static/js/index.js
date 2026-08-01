/**
 * LaptopRec — Drag-and-Drop Priority + Bobot Live Preview + Preset Kategori
 */

document.addEventListener('DOMContentLoaded', function () {

    // ══════════════════════════════════════════════════════
    //  1. PRIORITY DRAG (form atas — kartu prioritas)
    // ══════════════════════════════════════════════════════
    initDragList({
        listId:      'dragList',
        itemSel:     '.drag-card',
        dragClass:   'dragging',
        overClass:   'drag-over',
        onUpdate: function (list) {
            list.querySelectorAll('.drag-card').forEach(function (card, i) {
                const rank  = i + 1;
                const badge = card.querySelector('.drag-rank-badge');
                if (badge) badge.textContent = rank;
                const key   = card.dataset.key;
                const input = document.getElementById('rank_' + key.toLowerCase());
                if (input) input.value = rank;
            });
            const warning = document.getElementById('dupWarning');
            if (warning) warning.style.display = 'none';
        },
        sortOnLoad: true,
    });

    // ══════════════════════════════════════════════════════
    //  2. BOBOT SLIDERS — live normalization + Hitung Ulang
    // ══════════════════════════════════════════════════════
    (function initBobotSliders() {
        var container = document.getElementById('bobotSliders');
        if (!container) return;

        var sliders = Array.from(container.querySelectorAll('.bobot-range'));

        // Update semua: normalisasi nilai slider → tampilkan bobot di val_cx
        // + update gradient warna slider agar thumb menunjukkan posisi fill
        function updateAll() {
            var total = 0;
            sliders.forEach(function (s) {
                total += Math.max(1, parseInt(s.value) || 1);
            });

            sliders.forEach(function (s) {
                var raw = Math.max(1, parseInt(s.value) || 1);
                var w   = raw / total;

                // Teks bobot di sebelah kanan
                var el = document.getElementById('val_' + s.dataset.key);
                if (el) el.textContent = w.toFixed(3);

                // Gradient fill warna biru di belakang thumb
                var pct = ((raw - 1) / 99) * 100; // linear 1..100 → 0%..100%
                s.style.background =
                    'linear-gradient(90deg, #1D4ED8 0%, #60A5FA ' +
                    pct.toFixed(1) + '%, #E2E8F0 ' + pct.toFixed(1) + '%)';
            });
        }

        // Init + event listener
        updateAll();
        sliders.forEach(function (s) {
            s.addEventListener('input', updateAll);
        });

        // ── "Hitung Ulang": inject weights ke main form → submit ─────────────
        var recalcBtn = document.getElementById('bobotRecalcBtn');
        if (!recalcBtn) return;

        recalcBtn.addEventListener('click', function () {
            var mainForm = document.getElementById('rec-form');
            if (!mainForm) return;

            // Hitung normalized weights
            var total = 0;
            sliders.forEach(function (s) { total += Math.max(1, parseInt(s.value) || 1); });

            // Inject/update hidden inputs w_c1...w_c5 ke main form
            // Kirim RAW slider value (1-100), bukan normalized weight!
            // Backend akan normalisasi sendiri: custom_w = raw / sum(raw)
            sliders.forEach(function (s) {
                var key = s.dataset.key;           // "c1", "c2", ...

                var inp = document.getElementById('main_w_' + key);
                if (!inp) {
                    inp          = document.createElement('input');
                    inp.type     = 'hidden';
                    inp.id       = 'main_w_' + key;
                    inp.name     = 'w_' + key;
                    mainForm.appendChild(inp);
                }
                inp.value = s.value;  // raw integer 1-100 (bukan 0.333...)
            });

            // Submit main form — membawa semua filter (processor, RAM, dll.) + custom weights
            mainForm.submit();
        });
    }());

    // ══════════════════════════════════════════════════════
    //  3. PRESET KATEGORI PENGGUNAAN (BARU)
    //     gaming / office / pendidikan / entertainment
    // ══════════════════════════════════════════════════════
    (function initKategoriPresets() {
        var dataEl = document.getElementById('kategoriPresetsData');
        var group  = document.getElementById('kategoriBtnGroup');
        if (!dataEl || !group) return;

        var PRESETS = JSON.parse(dataEl.textContent);
        var form    = document.getElementById('rec-form');
        var hidden  = document.getElementById('kategoriInput');
        var hint    = document.getElementById('kategoriHint');

        function setSelect(name, value) {
            var el = form.querySelector('[name="' + name + '"]');
            if (el) el.value = value;
        }

        // Terapkan ranks preset: isi hidden input + urutkan ulang kartu drag
        function applyRanks(ranks) {
            Object.keys(ranks).forEach(function (key) {
                var input = document.getElementById('rank_' + key.toLowerCase());
                if (input) input.value = ranks[key];
                var card = document.querySelector('.drag-card[data-key="' + key + '"]');
                if (card) card.dataset.rank = ranks[key];
            });

            // Urutkan ulang kartu sesuai rank baru + perbarui badge
            var list = document.getElementById('dragList');
            if (!list) return;
            var cards = Array.from(list.querySelectorAll('.drag-card'));
            cards.sort(function (a, b) {
                return parseInt(a.dataset.rank) - parseInt(b.dataset.rank);
            });
            cards.forEach(function (el, i) {
                list.appendChild(el);
                var badge = el.querySelector('.drag-rank-badge');
                if (badge) badge.textContent = i + 1;
            });
        }

        function clearActive() {
            group.querySelectorAll('.kategori-btn').forEach(function (b) {
                b.classList.remove('active');
            });
        }

        group.addEventListener('click', function (e) {
            var btn = e.target.closest('.kategori-btn');
            if (!btn) return;

            // Tombol reset: kosongkan kategori & preferensi
            if (btn.id === 'kategoriReset') {
                clearActive();
                hidden.value = '';
                setSelect('processor', '');
                setSelect('ram_range', '');
                setSelect('storage_type', '');
                setSelect('storage_range', '');
                applyRanks({ C1: 1, C2: 2, C3: 3, C4: 4, C5: 5 });
                if (hint) hint.style.display = 'none';
                return;
            }

            var key    = btn.dataset.kategori;
            var preset = PRESETS[key];
            if (!preset) return;

            clearActive();
            btn.classList.add('active');
            hidden.value = key;

            // Isi preferensi CBF sesuai preset
            setSelect('processor',     preset.prefs.processor);
            setSelect('ram_range',     preset.prefs.ram_range);
            setSelect('storage_type',  preset.prefs.storage_type);
            setSelect('storage_range', preset.prefs.storage_range);

            // Terapkan urutan prioritas SAW sesuai preset
            applyRanks(preset.ranks);

            if (hint) hint.style.display = 'block';

            // Buka panel prioritas agar user melihat perubahan urutan
            var details = document.querySelector('.priority-wrapper');
            if (details) details.open = true;
        });
    }());

    // ══════════════════════════════════════════════════════
    //  Shared drag-list factory
    // ══════════════════════════════════════════════════════
    function initDragList(opts) {
        const list = document.getElementById(opts.listId);
        if (!list) return;

        // Sort items on load by data-rank
        if (opts.sortOnLoad) {
            const items = Array.from(list.querySelectorAll(opts.itemSel));
            items.sort(function (a, b) {
                return parseInt(a.dataset.rank) - parseInt(b.dataset.rank);
            });
            items.forEach(function (el) { list.appendChild(el); });
        }

        opts.onUpdate(list);

        let dragged = null;

        list.addEventListener('dragstart', function (e) {
            dragged = e.target.closest(opts.itemSel);
            if (!dragged) return;
            dragged.classList.add(opts.dragClass);
            e.dataTransfer.effectAllowed = 'move';
        });

        list.addEventListener('dragend', function () {
            if (dragged) dragged.classList.remove(opts.dragClass);
            list.querySelectorAll(opts.itemSel).forEach(function (el) {
                el.classList.remove(opts.overClass);
            });
            dragged = null;
        });

        list.addEventListener('dragover', function (e) {
            e.preventDefault();
            const target = e.target.closest(opts.itemSel);
            if (!target || target === dragged) return;
            list.querySelectorAll(opts.itemSel).forEach(function (el) {
                el.classList.remove(opts.overClass);
            });
            target.classList.add(opts.overClass);
            e.dataTransfer.dropEffect = 'move';
        });

        list.addEventListener('dragleave', function (e) {
            const target = e.target.closest(opts.itemSel);
            if (target) target.classList.remove(opts.overClass);
        });

        list.addEventListener('drop', function (e) {
            e.preventDefault();
            const target = e.target.closest(opts.itemSel);
            if (!target || target === dragged) return;
            target.classList.remove(opts.overClass);

            const all = Array.from(list.querySelectorAll(opts.itemSel));
            const di  = all.indexOf(dragged);
            const ti  = all.indexOf(target);

            if (di < ti) {
                list.insertBefore(dragged, target.nextSibling);
            } else {
                list.insertBefore(dragged, target);
            }

            opts.onUpdate(list);
        });
    }

});