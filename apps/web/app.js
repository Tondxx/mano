(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  /* ---------- Hinweis-Meldung ---------- */
  var toast = $('#toast'), toastTimer;
  function showToast(msg) {
    toast.textContent = msg;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove('show'); }, 2600);
  }

  /* ---------- Banner: stilisierte Klaviatur ---------- */
  (function () {
    var g = $('#keys'), NS = 'http://www.w3.org/2000/svg', x = 0, i, el;
    for (i = 0; i < 24; i++) {
      el = document.createElementNS(NS, 'rect');
      el.setAttribute('x', x); el.setAttribute('y', 8);
      el.setAttribute('width', 26); el.setAttribute('height', 130);
      el.setAttribute('rx', 2); el.setAttribute('fill', 'url(#key)');
      el.setAttribute('stroke', '#8a7f62'); el.setAttribute('stroke-width', '.8');
      g.appendChild(el);
      if ([0, 1, 3, 4, 5].indexOf(i % 7) > -1) {
        el = document.createElementNS(NS, 'rect');
        el.setAttribute('x', x + 18); el.setAttribute('y', 8);
        el.setAttribute('width', 16); el.setAttribute('height', 82);
        el.setAttribute('rx', 2); el.setAttribute('fill', 'url(#blk)');
        g.appendChild(el);
      }
      x += 26;
    }
  })();

  /* ---------- Bibliothek ---------- */
  var pieces = [
    { id: 'elise', title: 'Für Elise', comp: 'Ludwig van Beethoven', spine: '#8ea585' },
    { id: 'gymno', title: 'Gymnopédie Nr. 1', comp: 'Erik Satie', spine: '#b0614a' },
    { id: 'prael', title: 'Präludium in C-Dur', comp: 'Johann Sebastian Bach', spine: '#7f93a5' },
    { id: 'morgenlied', title: 'Morgenlied', comp: 'Beispielstück', spine: '#1b4a33', img: 'assets/system1-aus.svg' }
  ];
  var cards = $('#cards');
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  function renderCards(filter) {
    var q = (filter || '').trim().toLowerCase(), n = 0;
    cards.innerHTML = '';
    pieces.forEach(function (p) {
      if (q && (p.title + ' ' + p.comp).toLowerCase().indexOf(q) < 0) return;
      n++;
      var li = document.createElement('li');
      li.className = 'card';
      var art = p.img
        ? '<img src="' + p.img + '" alt="" aria-hidden="true">'
        : '<span class="staff-pair" aria-hidden="true"><i></i><i></i></span>';
      li.innerHTML =
        '<button type="button" class="card-open" data-open="' + p.id + '" aria-label="' + esc(p.title) + ', ' + esc(p.comp) + ' öffnen">' +
        '<span class="thumb" style="--spine:' + p.spine + '"><span class="thumb-title">' + esc(p.title) + '</span><span class="thumb-comp">' + esc(p.comp) + '</span>' + art + '</span>' +
        '<span class="meta"><span><span class="meta-t">' + esc(p.title) + '</span><span class="meta-c">' + esc(p.comp) + '</span></span></span></button>';
      var more = document.createElement('button');
      more.type = 'button'; more.className = 'more';
      more.setAttribute('aria-label', 'Weitere Aktionen für ' + p.title);
      more.innerHTML = '<svg class="ic"><use href="#i-dots"/></svg>';
      more.addEventListener('click', function () { showToast('Weitere Aktionen kommen in der nächsten Version'); });
      li.querySelector('.meta').appendChild(more);
      cards.appendChild(li);
    });
    $('#empty').hidden = n > 0;
  }
  renderCards();
  $('#search').addEventListener('input', function (e) { renderCards(e.target.value); });

  function setMode(list) {
    cards.classList.toggle('list', list);
    $('#mode-grid').setAttribute('aria-pressed', String(!list));
    $('#mode-list').setAttribute('aria-pressed', String(list));
  }
  $('#mode-grid').addEventListener('click', function () { setMode(false); });
  $('#mode-list').addEventListener('click', function () { setMode(true); });

  /* ---------- Navigation ---------- */
  var lib = $('#view-library'), rd = $('#view-reader');
  function go(where) {
    lib.hidden = where !== 'library';
    rd.hidden = where !== 'reader';
    window.scrollTo(0, 0);
    if (where === 'reader') $('#sheet-wrap').scrollTop = 0;
  }
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-open],[data-go],[data-toast]');
    if (!t) return;
    if (t.dataset.toast) { showToast(t.dataset.toast); return; }
    if (t.dataset.go) { e.preventDefault(); go(t.dataset.go); return; }
    if (t.dataset.open === 'morgenlied') go('reader');
    else showToast('Dieses Beispielstück ist noch nicht verfügbar');
  });

  /* ---------- Leseansicht ---------- */
  var mode = 'wenige';
  $$('#fing-seg button').forEach(function (b) {
    b.addEventListener('click', function () {
      mode = b.dataset.mode;
      $$('#fing-seg button').forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); });
      $('#sys1').src = 'assets/system1-' + mode + '.svg';
      $('#sys2').src = 'assets/system2-' + mode + '.svg';
    });
  });
  $$('.switch').forEach(function (s) {
    s.addEventListener('click', function () { s.setAttribute('aria-checked', String(s.getAttribute('aria-checked') !== 'true')); });
  });

  var page = 1, total = 3;
  function setPage(n) {
    page = Math.max(1, Math.min(total, n));
    $('#pagelabel').textContent = page + ' von ' + total;
    $('#prev').disabled = page === 1; $('#next').disabled = page === total;
    $('#prev').style.opacity = page === 1 ? .35 : 1; $('#next').style.opacity = page === total ? .35 : 1;
    if (page !== 1) showToast('In diesem Prototyp ist nur Seite 1 verfügbar');
    if (page !== 1) setTimeout(function () { setPage(1); }, 0);
  }
  $('#prev').addEventListener('click', function () { setPage(page - 1); });
  $('#next').addEventListener('click', function () { setPage(page + 1); });
  setPage(1);

  $('#fs').addEventListener('click', function () {
    var d = document.documentElement;
    if (document.fullscreenElement) document.exitFullscreen();
    else if (d.requestFullscreen) d.requestFullscreen().catch(function () { showToast('Vollbild ist hier nicht möglich'); });
    else showToast('Vollbild ist hier nicht möglich');
  });
  $('#panel-close').addEventListener('click', function () {
    document.body.classList.add('panel-closed');
  });
  $('#panel-open').addEventListener('click', function () { document.body.classList.remove('panel-closed'); });

  /* ---------- Handprofil ---------- */
  var spans = { 'Sexte': 6, 'Oktave': 8, 'Neunte': 9, 'Zehnte': 10 };
  var KEY = 'mano.griffweite';
  var selR = $('#sel-r'), selL = $('#sel-l'), saved = {};
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { saved = {}; }
  selR.value = spans[saved.rechts] ? saved.rechts : 'Oktave';
  selL.value = spans[saved.links] ? saved.links : 'Oktave';

  function drawKeys() {
    var n = spans[selR.value], W = 220, kw = (W - 6) / n, i, h = '';
    h += '<rect x="1.500" y="1.500" width="217" height="77" rx="6" fill="#fff" stroke="#8d8d83" stroke-width="1.500"/>';
    for (i = 0; i < n; i++) {
      var x = 3 + i * kw, on = (i === 0 || i === n - 1);
      h += '<rect x="' + x.toFixed(2) + '" y="3" width="' + kw.toFixed(2) + '" height="74" fill="' + (on ? '#d6e6cc' : '#fff') + '" stroke="#b9b6a8" stroke-width="1"/>';
    }
    for (i = 0; i < n - 1; i++) {
      if ([0, 1, 3, 4, 5].indexOf(i % 7) < 0) continue;
      var bx = 3 + (i + 1) * kw - kw * .3;
      h += '<rect x="' + bx.toFixed(2) + '" y="3" width="' + (kw * .6).toFixed(2) + '" height="46" rx="2" fill="#1d1d1b"/>';
    }
    var el = $('#kbd');
    el.innerHTML = h;
    el.setAttribute('aria-label', 'Klaviatur: größte Spannweite rechts ' + selR.value + ', links ' + selL.value);
  }
  function persist() {
    try { localStorage.setItem(KEY, JSON.stringify({ rechts: selR.value, links: selL.value })); } catch (e) { /* ohne Speicher weiter */ }
    drawKeys();
  }
  selR.addEventListener('change', persist);
  selL.addEventListener('change', persist);
  drawKeys();

  $('#recalc').addEventListener('click', function () { showToast('Fingersätze aktualisiert (Beispieldaten)'); });
})();
