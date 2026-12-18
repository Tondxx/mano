(function () {
  'use strict';
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var root = document.documentElement, body = document.body;
  var RM_KEY = 'mano.bewegungReduzieren';

  /* Bewegung reduzieren? (Klasse "rm" wird schon im <head> gesetzt) */
  function rm() { return root.classList.contains('rm'); }
  function reflow(el) { void el.offsetWidth; }

  /* ---------- Hinweis-Meldung ---------- */
  var toast = $('#toast'), toastTimer;
  function showToast(msg) {
    toast.textContent = msg;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { toast.classList.remove('show'); }, 2800);
  }

  /* ---------- Banner: stilisierte Klaviatur (Rückfall) ---------- */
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

  /* ---------- Banner-Foto (falls vorhanden) + Parallax ---------- */
  (function () {
    var bp = $('.banner-photo');
    function ok() { if (bp.naturalWidth > 0) bp.hidden = false; }
    if (bp.complete) ok(); else bp.addEventListener('load', ok);
    bp.addEventListener('error', function () { bp.remove(); });

    var media = $('#banner-media'), banner = $('.banner'), ticking = false;
    function update() {
      ticking = false;
      if (rm() || lib.hidden) return;
      var r = banner.getBoundingClientRect(), vh = window.innerHeight || 800;
      var p = (r.top + r.height / 2 - vh / 2) / vh; /* -1 .. 1 */
      media.style.setProperty('--py', (p * -22).toFixed(1) + 'px');
    }
    window.addEventListener('scroll', function () {
      if (!ticking) { ticking = true; requestAnimationFrame(update); }
    }, { passive: true });
    window.addEventListener('resize', update);
  })();

  /* ---------- Bibliothek ---------- */
  var pieces = [
    { id: 'elise', title: 'Für Elise', comp: 'Ludwig van Beethoven', spine: '#8ea585', cover: 'assets/cover-ginkgo.png' },
    { id: 'gymno', title: 'Gymnopédie Nr. 1', comp: 'Erik Satie', spine: '#b0614a', cover: 'assets/cover-terrakotta.png' },
    { id: 'prael', title: 'Präludium in C-Dur', comp: 'Johann Sebastian Bach', spine: '#7f93a5' },
    { id: 'morgenlied', title: 'Morgenlied', comp: 'Beispielstück', spine: '#1b4a33', img: 'assets/system1-aus.svg' }
  ];
  var cards = $('#cards');
  var lib = $('#view-library'), rd = $('#view-reader');
  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }

  /* Buchdeckel-Bilder prüfen; wenn vorhanden, später einsetzen */
  pieces.forEach(function (p) {
    if (!p.cover) return;
    var im = new Image();
    im.onload = function () { if (im.naturalWidth > 0) { p.coverOk = true; renderCards($('#search').value, false); } };
    im.src = p.cover;
  });

  function renderCards(filter, animate) {
    var q = (filter || '').trim().toLowerCase(), n = 0;
    cards.innerHTML = '';
    pieces.forEach(function (p) {
      if (q && (p.title + ' ' + p.comp).toLowerCase().indexOf(q) < 0) return;
      var li = document.createElement('li');
      li.className = 'card' + (animate ? ' rise' : '');
      if (animate) li.style.setProperty('--d', (620 + n * 110) + 'ms');
      n++;
      var art = p.img
        ? '<img src="' + p.img + '" alt="" aria-hidden="true">'
        : '<span class="staff-pair" aria-hidden="true"><i></i><i></i></span>';
      var inner = p.coverOk
        ? '<img class="cover" src="' + p.cover + '" alt="" aria-hidden="true">'
        : '<span class="thumb-title">' + esc(p.title) + '</span><span class="thumb-comp">' + esc(p.comp) + '</span>' + art;
      li.innerHTML =
        '<button type="button" class="card-open" data-open="' + p.id + '" aria-label="' + esc(p.title) + ', ' + esc(p.comp) + ' öffnen">' +
        '<span class="lift"><span class="thumb-shadow" aria-hidden="true"></span>' +
        '<span class="thumb' + (p.coverOk ? ' has-cover' : '') + '" style="--spine:' + p.spine + '">' + inner + '</span></span>' +
        '<span class="meta"><span><span class="meta-t">' + esc(p.title) + '</span><span class="meta-c">' + esc(p.comp) + '</span></span></span></button>';
      var more = document.createElement('button');
      more.type = 'button'; more.className = 'more';
      more.setAttribute('aria-label', 'Weitere Aktionen für ' + p.title);
      more.innerHTML = '<svg class="ic"><use href="#i-dots"/></svg>';
      more.addEventListener('click', function () { showToast('Weitere Aktionen kommen in der nächsten Version'); });
      li.appendChild(more);
      cards.appendChild(li);
    });
    $('#empty').hidden = n > 0;
  }
  renderCards('', true);
  $('#search').addEventListener('input', function (e) { renderCards(e.target.value, false); });

  function setMode(list) {
    cards.classList.toggle('list', list);
    $('#mode-grid').setAttribute('aria-pressed', String(!list));
    $('#mode-list').setAttribute('aria-pressed', String(list));
  }
  $('#mode-grid').addEventListener('click', function () { setMode(false); });
  $('#mode-list').addEventListener('click', function () { setMode(true); });

  /* ---------- Intro ---------- */
  function replayEnter() {
    lib.classList.remove('enter'); reflow(lib); lib.classList.add('enter');
  }
  (function intro() {
    var el = $('#intro'), done = false, t;
    function end() {
      if (done) return; done = true; clearTimeout(t);
      el.classList.add('out');
      body.classList.remove('intro-on');
      replayEnter();
      setTimeout(function () { el.hidden = true; }, 520);
    }
    if (rm()) { el.hidden = true; body.classList.remove('intro-on'); lib.classList.add('enter'); return; }
    el.addEventListener('pointerdown', end);
    el.addEventListener('keydown', end);
    t = setTimeout(end, 1100);
  })();

  /* ---------- Navigation ---------- */
  var hasVT = !!document.startViewTransition;
  function go(where, opts) {
    opts = opts || {};
    if (where === 'library') {
      lib.hidden = false; rd.hidden = true;
      renderCards($('#search').value, true);
      replayEnter();
    } else {
      lib.hidden = true; rd.hidden = false;
      $('#sheet-wrap').scrollTop = 0;
      if (!opts.vt && !rm()) { rd.classList.remove('zoom-in'); reflow(rd); rd.classList.add('zoom-in'); }
      startReveal(opts.vt ? 700 : 480);
    }
    window.scrollTo(0, 0);
  }

  /* Karte/Banner -> Leseansicht: aufschlagen per View Transition, sonst Zoom */
  function openReader(src) {
    if (hasVT && !rm() && src) {
      src.style.viewTransitionName = 'book';
      var vt = document.startViewTransition(function () {
        src.style.viewTransitionName = '';
        body.classList.add('vt');
        go('reader', { vt: true });
      });
      vt.finished.then(function () { body.classList.remove('vt'); }, function () { body.classList.remove('vt'); });
    } else {
      go('reader');
    }
  }

  /* ---------- Fingersätze: Notensysteme (inline, mit Rückfall auf <img>) ---------- */
  var mode = 'wenige';
  var systems = $$('.system-box').map(function (box) { return { box: box, n: box.dataset.n, svg: null }; });
  var fings = [], inlineOK = false;
  var handOn = { r: true, l: true };

  function textOf(r) { if (!r.ok) throw new Error('fetch'); return r.text(); }
  var loadP = Promise.resolve();
  if (window.fetch && location.protocol !== 'file:') {
    loadP = Promise.all(systems.map(function (s) {
      return Promise.all([
        fetch('assets/system' + s.n + '-alle.svg').then(textOf),
        fetch('assets/system' + s.n + '-wenige.svg').then(textOf)
      ]);
    })).then(function (res) {
      res.forEach(function (t, i) {
        var s = systems[i], tmp = document.createElement('div'), few = {};
        tmp.innerHTML = t[1];
        $$('.fing text', tmp).forEach(function (x) { few[x.getAttribute('x') + ',' + x.getAttribute('y')] = 1; });
        tmp.innerHTML = t[0];
        var svg = tmp.querySelector('svg');
        var w = parseFloat(svg.getAttribute('width')), h = parseFloat(svg.getAttribute('height'));
        svg.removeAttribute('width'); svg.removeAttribute('height');
        svg.setAttribute('viewBox', '0 0 ' + w + ' ' + h);
        svg.setAttribute('class', 'sys-svg');
        svg.setAttribute('role', 'img');
        var img = $('img.system', s.box);
        svg.setAttribute('aria-label', img.getAttribute('alt'));
        var list = $$('.fing', svg).map(function (g) {
          var tx = $('text', g), x = parseFloat(tx.getAttribute('x')), y = parseFloat(tx.getAttribute('y'));
          return { el: g, x: x, few: !!few[tx.getAttribute('x') + ',' + tx.getAttribute('y')], hand: y < 2000 ? 'r' : 'l', sys: i };
        });
        list.sort(function (a, b) { return a.x - b.x; });
        fings = fings.concat(list);
        s.svg = svg;
        img.parentNode.replaceChild(svg, img);
      });
      inlineOK = true;
      applyMode(mode, true);
    }).catch(function () { inlineOK = false; });
  }

  function applyMode(m, instant) {
    if (!inlineOK) return;
    if (instant) { body.classList.add('fx-off'); }
    var k = 0, step = rm() ? 0 : 55;
    fings.forEach(function (f) {
      var want = m !== 'aus' && (m === 'alle' || f.few) && handOn[f.hand];
      var was = f.el.classList.contains('on');
      if (want !== was) f.el.style.setProperty('--fd', want ? Math.min(k++ * step, 1500) + 'ms' : '0ms');
      f.el.classList.toggle('on', want);
    });
    if (instant) { reflow(body); body.classList.remove('fx-off'); }
  }

  /* Rückfall ohne fetch (z. B. file://): Bilder überblenden */
  function swapImages(m) {
    systems.forEach(function (s) {
      var old = $('img.system:not(.xf)', s.box);
      if (!old) return;
      var src = 'assets/system' + s.n + '-' + m + '.svg';
      if (rm()) { old.src = src; return; }
      var neu = document.createElement('img');
      neu.className = 'system xf'; neu.alt = ''; neu.setAttribute('aria-hidden', 'true');
      neu.onload = function () {
        requestAnimationFrame(function () { neu.classList.add('in'); });
        setTimeout(function () { old.src = src; neu.remove(); }, 480);
      };
      neu.src = src;
      s.box.insertBefore(neu, old.nextSibling);
    });
  }

  function setFing(m, instantNone) {
    mode = m;
    $$('#fing-seg button').forEach(function (x) { x.setAttribute('aria-checked', String(x.dataset.mode === m)); });
    if (inlineOK) applyMode(m, false); else swapImages(m);
  }
  $$('#fing-seg button').forEach(function (b) {
    b.addEventListener('click', function () { setFing(b.dataset.mode); });
  });

  /* Fingersätze beim Betreten nacheinander aufpoppen lassen */
  var revealT;
  function startReveal(delay) {
    clearTimeout(revealT);
    loadP.then(function () {
      if (inlineOK) applyMode('aus', true);
      else $$('img.system:not(.xf)').forEach(function (im, i) { im.src = 'assets/system' + (i + 1) + '-aus.svg'; });
      reach.classList.remove('show');
      revealT = setTimeout(function () {
        if (inlineOK) applyMode(mode, false); else swapImages(mode);
        updateReach();
      }, rm() ? 0 : delay);
    });
  }

  /* Hand-Schalter */
  var swR = $('[aria-labelledby="t-r"]'), swL = $('[aria-labelledby="t-l"]');
  function bindHand(sw, key) {
    sw.addEventListener('click', function () {
      var on = sw.getAttribute('aria-checked') !== 'true';
      sw.setAttribute('aria-checked', String(on));
      handOn[key] = on;
      applyMode(mode, false);
    });
  }
  bindHand(swR, 'r'); bindHand(swL, 'l');

  /* ---------- Fragliche Stelle & weiter Griff ---------- */
  var reach = $('#reach');
  function updateReach() {
    var weit = ['Sexte', 'Oktave'].indexOf(selL.value) > -1;
    reach.classList.toggle('show', weit);
  }

  var noteNames = ['C', 'D', 'E', 'F', 'G', 'A', 'H'], noteIdx = 2, noteOk = false;
  var ask = $('#ask');
  ask.addEventListener('click', function () { openModal($('#m-note'), '#n-ok'); });
  function drawNote() { $('#n-val').textContent = noteNames[noteIdx]; }
  $('#n-up').addEventListener('click', function () { noteIdx = (noteIdx + 1) % 7; drawNote(); });
  $('#n-down').addEventListener('click', function () { noteIdx = (noteIdx + 6) % 7; drawNote(); });
  $('#n-ok').addEventListener('click', function () {
    closeModal($('#m-note'));
    ask.classList.add('ok');
    ask.setAttribute('aria-label', 'Note bestätigt: ' + noteNames[noteIdx]);
    showToast('Danke! Die Note ' + noteNames[noteIdx] + ' wurde übernommen (Beispiel).');
  });
  drawNote();

  /* ---------- Modale Fenster ---------- */
  var modalFocus = null;
  function openModal(m, focusSel) {
    modalFocus = document.activeElement;
    m.hidden = false; reflow(m); m.classList.add('open');
    var f = $(focusSel || 'button', m); if (f) f.focus();
  }
  function closeModal(m) {
    m.classList.remove('open');
    setTimeout(function () { m.hidden = true; }, rm() ? 0 : 300);
    if (modalFocus && modalFocus.focus) modalFocus.focus();
  }
  $$('.modal').forEach(function (m) {
    m.addEventListener('click', function (e) { if (e.target.closest('[data-close]')) closeModal(m); });
  });

  /* ---------- Einstellungen ---------- */
  var swRm = $('#sw-rm');
  function setRm(on, save) {
    root.classList.toggle('rm', on);
    swRm.setAttribute('aria-checked', String(on));
    if (save) { try { localStorage.setItem(RM_KEY, on ? '1' : '0'); } catch (e) { /* ohne Speicher weiter */ } }
  }
  swRm.setAttribute('aria-checked', String(rm()));
  swRm.addEventListener('click', function () { setRm(!rm(), true); });

  /* ---------- Klicks (Sammelhandler) ---------- */
  document.addEventListener('click', function (e) {
    var t = e.target.closest('[data-open],[data-go],[data-toast],[data-flow],[data-settings],[data-handprofil]');
    if (!t) return;
    if (t.dataset.toast) { showToast(t.dataset.toast); return; }
    if (t.hasAttribute('data-settings')) { swRm.setAttribute('aria-checked', String(rm())); openModal($('#m-settings'), '#sw-rm'); return; }
    if (t.dataset.flow) { openFlow(t.dataset.flow); return; }
    if (t.hasAttribute('data-handprofil')) {
      go('reader');
      document.body.classList.remove('panel-closed');
      setTimeout(function () { var h = $('#hp'); if (h) h.scrollIntoView({ block: 'start', behavior: rm() ? 'auto' : 'smooth' }); }, 300);
      return;
    }
    if (t.dataset.go) { e.preventDefault(); if (t.dataset.go === 'library' && lib.hidden) go('library'); return; }
    if (t.dataset.open === 'morgenlied') openReader(t.closest('.banner') || $('.thumb', t));
    else showToast('Dieses Beispielstück ist noch nicht verfügbar');
  });

  /* ---------- Leseansicht ---------- */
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

  /* Seitenleiste gleitet ein/aus; das Blatt wird per FLIP weich nachgeführt */
  var panel = $('#panel');
  function togglePanel(open) {
    var sheet = $('.sheet'), anim = !rm() && panel.animate && window.innerWidth > 820;
    var before = sheet.getBoundingClientRect();
    body.classList.toggle('panel-closed', !open);
    if (!anim) return;
    var after = sheet.getBoundingClientRect();
    if (after.width > 0) {
      var sx = before.width / after.width, dx = before.left - after.left;
      sheet.animate([
        { transformOrigin: '0 0', transform: 'translate(' + dx + 'px,0) scale(' + sx + ')' },
        { transformOrigin: '0 0', transform: 'none' }
      ], { duration: 520, easing: 'cubic-bezier(.2,.8,.2,1)' });
    }
    if (open) {
      panel.animate([{ transform: 'translateX(70px)', opacity: 0 }, { transform: 'none', opacity: 1 }],
        { duration: 480, easing: 'cubic-bezier(.2,.8,.2,1)' });
    } else {
      panel.style.visibility = 'visible';
      panel.animate([{ transform: 'none', opacity: 1 }, { transform: 'translateX(70px)', opacity: 0 }],
        { duration: 340, easing: 'ease-in' }).onfinish = function () { panel.style.visibility = ''; };
    }
  }
  $('#panel-close').addEventListener('click', function () { togglePanel(false); $('#panel-open').focus(); });
  $('#panel-open').addEventListener('click', function () { togglePanel(true); });

  /* ---------- Handprofil + Klaviatur ---------- */
  var spans = { 'Sexte': 6, 'Oktave': 8, 'Neunte': 9, 'Zehnte': 10 };
  var KEY = 'mano.griffweite';
  var selR = $('#sel-r'), selL = $('#sel-l'), saved = {}, kbdHand = 'r';
  try { saved = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { saved = {}; }
  selR.value = spans[saved.rechts] ? saved.rechts : 'Oktave';
  selL.value = spans[saved.links] ? saved.links : 'Oktave';

  function drawKeys() {
    var sel = kbdHand === 'r' ? selR : selL;
    var n = spans[sel.value], W = 220, kw = (W - 6) / n, i, h = '';
    h += '<rect x="1.5" y="1.5" width="217" height="77" rx="6" fill="#fff" stroke="#8d8d83" stroke-width="1.5"/>';
    for (i = 0; i < n; i++) {
      var x = 3 + i * kw;
      h += '<rect x="' + x.toFixed(2) + '" y="3" width="' + kw.toFixed(2) + '" height="74" fill="#fff" stroke="#b9b6a8" stroke-width="1"/>';
    }
    for (i = 0; i < n; i++) {
      var x2 = 3 + i * kw, end = (i === 0 || i === n - 1);
      h += '<rect class="lit' + (end ? ' end' : '') + '" style="--i:' + i + '" x="' + x2.toFixed(2) + '" y="3" width="' + kw.toFixed(2) + '" height="74" fill="#cfe3c2"/>';
    }
    for (i = 0; i < n - 1; i++) {
      if ([0, 1, 3, 4, 5].indexOf(i % 7) < 0) continue;
      var bx = 3 + (i + 1) * kw - kw * .3;
      h += '<rect x="' + bx.toFixed(2) + '" y="3" width="' + (kw * .6).toFixed(2) + '" height="46" rx="2" fill="#1d1d1b"/>';
    }
    var el = $('#kbd');
    el.innerHTML = h;
    var txt = (kbdHand === 'r' ? 'Rechte' : 'Linke') + ' Hand: größte Spanne ' + sel.value;
    el.setAttribute('aria-label', 'Klaviatur: ' + txt);
    $('#kbd-cap').textContent = txt;
  }
  function persist(which) {
    try { localStorage.setItem(KEY, JSON.stringify({ rechts: selR.value, links: selL.value })); } catch (e) { /* ohne Speicher weiter */ }
    kbdHand = which; drawKeys(); updateReach();
  }
  selR.addEventListener('change', function () { persist('r'); });
  selL.addEventListener('change', function () { persist('l'); });
  drawKeys();

  /* ---------- Neu berechnen: kurze Fortschrittsanimation ---------- */
  var recalc = $('#recalc'), busy = false;
  recalc.addEventListener('click', function () {
    if (busy) return; busy = true;
    var lab = $('#recalc-label'), steps = ['Hände prüfen …', 'Griffe suchen …', 'Fingersätze setzen …'];
    recalc.classList.add('busy'); recalc.setAttribute('aria-busy', 'true');
    var sheet = $('.sheet'); sheet.classList.remove('calc'); reflow(sheet); sheet.classList.add('calc');
    lab.textContent = steps[0];
    setTimeout(function () { lab.textContent = steps[1]; }, 700);
    setTimeout(function () { lab.textContent = steps[2]; if (inlineOK) applyMode('aus', false); }, 1400);
    setTimeout(function () {
      lab.textContent = 'Fertig';
      if (inlineOK) applyMode(mode, false); else swapImages(mode);
    }, 2000);
    setTimeout(function () {
      lab.textContent = 'Neu berechnen';
      recalc.classList.remove('busy'); recalc.removeAttribute('aria-busy'); sheet.classList.remove('calc');
      busy = false;
      showToast('Fingersätze aktualisiert (Beispieldaten)');
    }, 2800);
  });

  /* ---------- Foto-/PDF-Ablauf (Demonstration mit Beispieldaten) ---------- */
  var flowEl = $('#flow'), stage = $('#stage'), finder = $('#finder'), photo = $('#photo');
  var flowT = [], flowKind = 'foto', flowStep = 0, flowFocus = null;
  function sched(fn, ms) { flowT.push(setTimeout(fn, ms)); }
  function stopFlowTimers() { flowT.forEach(clearTimeout); flowT = []; }

  var TEXTS = {
    foto: {
      dots: ['Foto', 'Erkennen', 'Fertig'],
      1: ['Halte das iPad über die Noten', 'Der Rahmen zeigt dir, wann es passt.', 'Foto aufnehmen'],
      2: ['Ich lese deine Noten …', 'Das dauert nur einen Moment.', ''],
      3: ['Fertig!', 'Deine Noten sind bereit. Die Fingersätze habe ich schon vorgeschlagen.', 'Noten ansehen']
    },
    pdf: {
      dots: ['Datei', 'Erkennen', 'Fertig'],
      1: ['Deine Datei ist bereit', 'Beispiel.pdf, 1 Seite', 'Noten erkennen'],
      2: ['Ich lese deine Noten …', 'Das dauert nur einen Moment.', ''],
      3: ['Fertig!', 'Deine Noten sind bereit. Die Fingersätze habe ich schon vorgeschlagen.', 'Noten ansehen']
    }
  };
  var CHIPS = ['Violinschlüssel erkannt', 'Bassschlüssel erkannt', 'Taktart 4/4', '4 Takte gefunden'];

  function openFlow(kind) {
    flowKind = kind; flowFocus = document.activeElement;
    flowEl.dataset.kind = kind;
    var T = TEXTS[kind];
    $$('#dots .dot span').forEach(function (s, i) { s.textContent = T.dots[i]; });
    $('#flow-cta').hidden = false;
    flowEl.hidden = false; reflow(flowEl);
    body.classList.add('no-scroll');
    flowEl.classList.add('open');
    setStep(1);
  }

  function setStep(n) {
    stopFlowTimers();
    flowStep = n;
    var T = TEXTS[flowKind][n], cta = $('#flow-cta');
    stage.dataset.step = n;
    $$('#dots .dot').forEach(function (d, i) {
      d.classList.toggle('now', i === n - 1);
      d.classList.toggle('past', i < n - 1);
      if (i === n - 1) d.setAttribute('aria-current', 'step'); else d.removeAttribute('aria-current');
    });
    $('#flow-title').textContent = T[0];
    $('#flow-sub').textContent = T[1];
    cta.textContent = T[2] || 'Bitte warten';
    cta.classList.toggle('wait', !T[2]);
    cta.disabled = !T[2];
    cta.setAttribute('aria-hidden', T[2] ? 'false' : 'true');
    if (n === 1) {
      stage.classList.remove('locked', 'scan', 'done');
      $$('.row', photo).forEach(function (r) { r.classList.remove('on'); });
      $('#found').innerHTML = '';
      $('#done-mark').classList.remove('show');
      finder.classList.remove('locked');
      reflow(stage);
      if (flowKind === 'foto') sched(function () { finder.classList.add('locked'); }, 1500);
      cta.focus({ preventScroll: true });
    } else if (n === 2) {
      stage.classList.add('scan');
      var found = $('#found');
      sched(function () { $('.r1', photo).classList.add('on'); }, 1100);
      sched(function () { $('.r2', photo).classList.add('on'); }, 2300);
      CHIPS.forEach(function (c, i) {
        sched(function () {
          var s = document.createElement('span');
          s.textContent = c; found.appendChild(s);
          reflow(s); s.classList.add('in');
        }, 1500 + i * 650);
      });
      sched(function () { setStep(3); }, 4600);
    } else if (n === 3) {
      stage.classList.remove('scan'); stage.classList.add('done');
      $('#done-mark').classList.add('show');
      cta.disabled = false;
      sched(function () { cta.focus({ preventScroll: true }); }, 400);
    }
  }

  $('#flow-cta').addEventListener('click', function () {
    if (flowStep === 1) {
      var fl = $('#flash');
      fl.classList.remove('go'); reflow(fl); fl.classList.add('go');
      stopFlowTimers();
      sched(function () { setStep(2); }, flowKind === 'foto' ? 260 : 80);
    } else if (flowStep === 3) {
      finishFlow();
    }
  });

  function closeFlow(keepFocus) {
    stopFlowTimers();
    flowEl.classList.remove('open');
    body.classList.remove('no-scroll');
    setTimeout(function () { flowEl.hidden = true; }, rm() ? 0 : 480);
    if (!keepFocus && flowFocus && flowFocus.focus) flowFocus.focus();
  }
  function finishFlow() {
    go('reader');
    closeFlow(true);
  }
  $('#flow-close').addEventListener('click', function () { closeFlow(false); });

  /* ---------- Tastatur: Escape und Fokus im Fenster halten ---------- */
  document.addEventListener('keydown', function (e) {
    var top = !flowEl.hidden && !$$('.modal.open').length ? flowEl : $$('.modal.open')[0];
    if (e.key === 'Escape') {
      var m = $$('.modal.open')[0];
      if (m) closeModal(m); else if (!flowEl.hidden) closeFlow(false);
      return;
    }
    if (e.key === 'Tab' && top) {
      var f = $$('button:not([disabled]):not([hidden]),[href],select,input', top).filter(function (x) { return x.offsetParent !== null || x === document.activeElement; });
      if (!f.length) return;
      var first = f[0], last = f[f.length - 1];
      if (!top.contains(document.activeElement)) { first.focus(); e.preventDefault(); }
      else if (e.shiftKey && document.activeElement === first) { last.focus(); e.preventDefault(); }
      else if (!e.shiftKey && document.activeElement === last) { first.focus(); e.preventDefault(); }
    }
  });
})();
