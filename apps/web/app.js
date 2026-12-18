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
  var realPieces = [], apiOK = false, cur = null, realMode = false;
  var SPINES = ['#1b4a33', '#8ea585', '#b0614a', '#7f93a5'];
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
    realPieces.concat(pieces).forEach(function (p) {
      if (q && (p.title + ' ' + p.comp).toLowerCase().indexOf(q) < 0) return;
      var li = document.createElement('li');
      li.className = 'card' + (animate ? ' rise' : '');
      if (animate) li.style.setProperty('--d', (620 + n * 110) + 'ms');
      n++;
      var art = p.real
        ? '<img class="pg" src="' + p.img + '" alt="" aria-hidden="true" loading="lazy">'
        : p.img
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
      if (p.real) {
        var more = document.createElement('button');
        more.type = 'button'; more.className = 'more';
        more.setAttribute('aria-label', 'Weitere Aktionen für ' + p.title);
        more.setAttribute('aria-haspopup', 'menu');
        more.innerHTML = '<svg class="ic"><use href="#i-dots"/></svg>';
        more.addEventListener('click', function (e) { e.stopPropagation(); if (!menuEl.hidden && menuPiece === p) closeMenu(); else openMenu(p, more); });
        li.appendChild(more);
      }
      cards.appendChild(li);
    });
    $('#empty').hidden = n > 0;
  }
  renderCards('', true);

  /* ---------- Zuletzt geöffnet ---------- */
  var LAST_KEY = 'mano.zuletzt';
  function readLast() {
    try { var v = JSON.parse(localStorage.getItem(LAST_KEY)); return v && v.id ? v : null; } catch (e) { return null; }
  }
  function writeLast(v) {
    try { if (v) localStorage.setItem(LAST_KEY, JSON.stringify(v)); else localStorage.removeItem(LAST_KEY); } catch (e) { /* ohne Speicher weiter */ }
  }
  function remember() {
    if (!cur) return;
    writeLast({ id: cur.score.id, page: cur.page });
  }
  /* gemerktes Stück, falls es noch in der Bibliothek liegt */
  function lastInfo() {
    var l = readLast(), p;
    if (!l) return null;
    for (var i = 0; i < realPieces.length; i++) if (realPieces[i].id === l.id) p = realPieces[i];
    if (!p) return null;
    return { id: p.id, page: Math.max(0, Math.min((p.count || 1) - 1, l.page | 0)), piece: p };
  }
  function updateBanner() {
    var info = apiOK ? lastInfo() : null, b = $('.banner');
    var prev = $('#banner-prev'), btn = $('.banner .btn');
    if (info) {
      $('.banner h2').textContent = info.piece.title;
      $('.banner-sub').textContent = 'Seite ' + (info.page + 1) + ' von ' + (info.piece.count || 1);
      btn.dataset.open = 'last';
      prev.src = '/api/pages/' + encodeURIComponent(info.id) + '/' + info.page + '.png';
      prev.hidden = false; b.classList.add('has-prev');
    } else {
      $('.banner h2').textContent = 'Morgenlied';
      $('.banner-sub').textContent = 'Seite 1 von 3';
      btn.dataset.open = 'morgenlied';
      prev.hidden = true; prev.removeAttribute('src'); b.classList.remove('has-prev');
    }
  }

  /* ---------- Stück-Menü: Umbenennen, Löschen ---------- */
  var menuEl = $('#piece-menu'), menuPiece = null, menuBtn = null;
  function closeMenu() { menuEl.hidden = true; menuPiece = null; }
  function openMenu(p, btn) {
    menuPiece = p; menuBtn = btn; menuEl.hidden = false;
    var r = btn.getBoundingClientRect(), w = menuEl.offsetWidth, h = menuEl.offsetHeight;
    menuEl.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, r.right - w)) + 'px';
    menuEl.style.top = Math.max(8, Math.min(window.innerHeight - h - 8, r.bottom + 4)) + 'px';
    $('button', menuEl).focus();
  }
  document.addEventListener('click', function (e) {
    if (!menuEl.hidden && !e.target.closest('#piece-menu') && !e.target.closest('.more')) closeMenu();
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !menuEl.hidden) { var b = menuBtn; closeMenu(); if (b) b.focus(); } });
  $('#menu-rename').addEventListener('click', function () {
    var p = menuPiece; closeMenu(); if (!p) return;
    renameCtx = p; $('#rn-input').value = p.title; $('#rn-err').textContent = '';
    openModal($('#m-rename'), '#rn-input');
    $('#rn-input').select();
  });
  $('#menu-delete').addEventListener('click', function () {
    var p = menuPiece; closeMenu(); if (!p) return;
    deleteCtx = p; $('#dl-name').textContent = p.title;
    openModal($('#m-delete'), '#dl-cancel');
  });
  var renameCtx = null, deleteCtx = null;
  function doRename() {
    var p = renameCtx, v = $('#rn-input').value.trim(), ok = $('#rn-ok');
    if (!p) return;
    if (!v || v.length > 80) { $('#rn-err').textContent = 'Bitte gib einen Namen mit 1 bis 80 Zeichen ein.'; return; }
    ok.disabled = true;
    fetch('/api/scores/' + encodeURIComponent(p.id), {
      method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ title: v })
    }).then(jsonOf).then(function () {
      ok.disabled = false; closeModal($('#m-rename'));
      if (cur && cur.score.id === p.id) { cur.score.title = v; $('.reader-title').textContent = v; }
      showToast('Der Name wurde geändert.');
      refreshScores();
    }).catch(function (e) {
      ok.disabled = false;
      $('#rn-err').textContent = e && e.server ? e.message : 'Umbenennen hat nicht geklappt. Bitte versuche es noch einmal.';
    });
  }
  $('#rn-ok').addEventListener('click', doRename);
  $('#rn-input').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); doRename(); } });
  $('#dl-ok').addEventListener('click', function () {
    var p = deleteCtx, ok = $('#dl-ok');
    if (!p) return;
    ok.disabled = true;
    fetch('/api/scores/' + encodeURIComponent(p.id), { method: 'DELETE' }).then(jsonOf).then(function () {
      ok.disabled = false; closeModal($('#m-delete'));
      var l = readLast(); if (l && l.id === p.id) writeLast(null);
      showToast('Das Stück wurde gelöscht.');
      refreshScores();
    }).catch(function (e) {
      ok.disabled = false; closeModal($('#m-delete'));
      showToast(e && e.server ? e.message : 'Löschen hat nicht geklappt. Bitte versuche es noch einmal.');
    });
  });

  /* Gespeicherte Stücke vom Server holen (ohne Server bleibt es bei den Beispielen) */
  function jsonOf(r) {
    return r.text().then(function (t) {
      var j = null, err;
      try { j = JSON.parse(t); } catch (e) { j = null; }
      if (!r.ok || !j || j.error) {
        err = new Error((j && j.error) || 'Mano hat nicht geantwortet. Bitte versuche es noch einmal.');
        err.server = true; throw err;
      }
      return j;
    });
  }
  function refreshScores() {
    if (!window.fetch || location.protocol === 'file:') return Promise.resolve();
    return fetch('/api/scores').then(jsonOf).then(function (list) {
      apiOK = true;
      realPieces = (Array.isArray(list) ? list : []).map(function (it, i) {
        return {
          id: it.id, real: true, title: it.title || 'Ohne Titel',
          count: it.pages || 1, comp: it.pages === 1 ? '1 Seite' : (it.pages || 0) + ' Seiten',
          spine: SPINES[i % SPINES.length], img: '/api/pages/' + encodeURIComponent(it.id) + '/0.png'
        };
      });
      renderCards($('#search').value, false); updateBanner();
    }).catch(function () { apiOK = false; updateBanner(); });
  }
  refreshScores();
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
      updateBanner(); refreshScores();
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
    if (realMode) { onRealMode(); return; }
    if (inlineOK) applyMode(m, false); else swapImages(m);
  }
  $$('#fing-seg button').forEach(function (b) {
    b.addEventListener('click', function () { setFing(b.dataset.mode); });
  });

  /* Fingersätze beim Betreten nacheinander aufpoppen lassen */
  var revealT;
  function startReveal(delay) {
    clearTimeout(revealT);
    if (realMode) {
      renderOverlay();
      revealT = setTimeout(function () { applyReal(false); }, rm() ? 0 : delay);
      return;
    }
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
      if (realMode) { applyReal(false); renderMarks(); return; }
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
  var ask = $('#ask'), noteCtx = null;
  var MN_TEXT = $('#mn-text').textContent;
  ask.addEventListener('click', function () {
    noteCtx = null;
    $('#mn-text').textContent = MN_TEXT; $('#n-del').hidden = true;
    drawNote();
    openModal($('#m-note'), '#n-ok');
  });
  var PN = ['C', 'Cis', 'D', 'Dis', 'E', 'F', 'Fis', 'G', 'Gis', 'A', 'B', 'H'];
  function drawNote() {
    if (noteCtx) {
      var p = noteCtx.pitch;
      $('#n-val').innerHTML = PN[p % 12] + '<small>' + (Math.floor(p / 12) - 1) + '</small>';
    } else $('#n-val').textContent = noteNames[noteIdx];
  }
  function stepNote(d) {
    if (noteCtx) noteCtx.pitch = Math.max(21, Math.min(108, noteCtx.pitch + d));
    else noteIdx = (noteIdx + (d > 0 ? 1 : 6)) % 7;
    drawNote();
  }
  $('#n-up').addEventListener('click', function () { stepNote(1); });
  $('#n-down').addEventListener('click', function () { stepNote(-1); });
  $('#n-ok').addEventListener('click', function () {
    if (noteCtx) { saveNote({ pitch: noteCtx.pitch }); return; }
    closeModal($('#m-note'));
    ask.classList.add('ok');
    ask.setAttribute('aria-label', 'Note bestätigt: ' + noteNames[noteIdx]);
    showToast('Danke! Die Note ' + noteNames[noteIdx] + ' wurde übernommen (Beispiel).');
  });
  $('#n-del').addEventListener('click', function () { if (noteCtx) saveNote({ deleted: true }); });
  drawNote();

  /* Korrektur einer echten Note: speichern, danach Fingersatz neu berechnen */
  function saveNote(payload) {
    var c = cur, ctx = noteCtx, ok = $('#n-ok'), del = $('#n-del');
    if (!c || !ctx) return;
    ok.disabled = true; del.disabled = true;
    fetch('/api/scores/' + encodeURIComponent(c.score.id) + '/notes/' + encodeURIComponent(ctx.note.id), {
      method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload)
    }).then(jsonOf).then(function (n) {
      ok.disabled = false; del.disabled = false;
      var pg = c.score.pages[c.page];
      if (payload.deleted) {
        pg.notes = pg.notes.filter(function (x) { return x.id !== ctx.note.id; });
      } else {
        Object.keys(n).forEach(function (k) { ctx.note[k] = n[k]; });
        ctx.note.pitch = payload.pitch; ctx.note.uncertain = false;
      }
      closeModal($('#m-note'));
      if (c.fing) delete c.fing[ctx.note.id];
      if (c === cur) { renderOverlay(); applyReal(true); }
      showToast(payload.deleted ? 'Die Note wurde entfernt.' : 'Danke! Die Note wurde übernommen.');
      loadFingering();
    }).catch(function (e) {
      ok.disabled = false; del.disabled = false;
      showToast(e && e.server ? e.message : 'Speichern hat nicht geklappt. Bitte versuche es noch einmal.');
    });
  }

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
    if (t.dataset.open === 'morgenlied') { openDemo(); openReader(t.closest('.banner') || $('.thumb', t)); }
    else if (t.dataset.open === 'last' && lastInfo()) openScore(lastInfo().id, lastInfo().page, t.closest('.banner'));
    else if (realPieces.some(function (p) { return p.id === t.dataset.open; })) openScore(t.dataset.open);
    else showToast('Dieses Beispielstück ist noch nicht verfügbar');
  });

  /* ---------- Leseansicht ---------- */
  var page = 1, total = 3;
  function setPager(p, n) {
    $('#pagelabel').textContent = p + ' von ' + n;
    $('#prev').disabled = p === 1; $('#next').disabled = p === n;
    $('#prev').style.opacity = p === 1 ? .35 : 1; $('#next').style.opacity = p === n ? .35 : 1;
  }
  function setPage(n) {
    page = Math.max(1, Math.min(total, n));
    setPager(page, total);
    if (page !== 1) showToast('In diesem Beispiel gibt es nur Seite 1.');
    if (page !== 1) setTimeout(function () { setPage(1); }, 0);
  }
  function gotoReal(i) {
    if (!cur) return;
    var n = cur.score.pages.length;
    i = Math.max(0, Math.min(n - 1, i));
    if (i === cur.page) return;
    cur.page = i;
    renderPage(); setPager(i + 1, n); remember();
    $('#sheet-wrap').scrollTop = 0;
  }
  $('#prev').addEventListener('click', function () { if (realMode) gotoReal(cur.page - 1); else setPage(page - 1); });
  $('#next').addEventListener('click', function () { if (realMode) gotoReal(cur.page + 1); else setPage(page + 1); });
  setPage(1);

  /* Wischen zum Blättern (nur echte Stücke) */
  (function () {
    var w = $('#sheet-wrap'), x0 = 0, y0 = 0, t0 = 0, on = false;
    w.addEventListener('touchstart', function (e) {
      on = e.touches.length === 1;
      if (on) { x0 = e.touches[0].clientX; y0 = e.touches[0].clientY; t0 = Date.now(); }
    }, { passive: true });
    w.addEventListener('touchend', function (e) {
      if (!on || !realMode || !cur) return; on = false;
      var t = e.changedTouches[0], dx = t.clientX - x0, dy = t.clientY - y0;
      if (Math.abs(dx) > 70 && Math.abs(dy) < 50 && Math.abs(dx) > Math.abs(dy) * 2 && Date.now() - t0 < 700) {
        gotoReal(cur.page + (dx < 0 ? 1 : -1));
      }
    }, { passive: true });
  })();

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
    if (realMode) loadFingering();
  }
  selR.addEventListener('change', function () { persist('r'); });
  selL.addEventListener('change', function () { persist('l'); });
  drawKeys();

  /* ---------- Neu berechnen: kurze Fortschrittsanimation ---------- */
  var recalc = $('#recalc'), busy = false;
  recalc.addEventListener('click', function () {
    if (busy) return;
    if (realMode) {
      busy = true;
      var lb = $('#recalc-label'), tt = Date.now();
      recalc.classList.add('busy'); recalc.setAttribute('aria-busy', 'true');
      lb.textContent = 'Fingersätze setzen …';
      loadFingering().then(function () {
        setTimeout(function () {
          lb.textContent = 'Neu berechnen';
          recalc.classList.remove('busy'); recalc.removeAttribute('aria-busy');
          busy = false;
        }, Math.max(0, 900 - (Date.now() - tt)));
      });
      return;
    }
    busy = true;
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
      showToast('Fingersätze aktualisiert (Beispiel)');
    }, 2800);
  });

  /* ---------- Echte Stücke: Seite, Fingersatz, Markierungen ---------- */
  var NS = 'http://www.w3.org/2000/svg';
  var GRIFF = { Sexte: [9, 6], Oktave: [12, 9], Neunte: [14, 11], Zehnte: [16, 13] }; /* Halbtöne, wie hand-model/griffweite.py */
  function profileObj() {
    var r = GRIFF[selR.value] || GRIFF.Oktave, l = GRIFF[selL.value] || GRIFF.Oktave;
    return { R: { max: r[0], comfortable: r[1] }, L: { max: l[0], comfortable: l[1] } };
  }
  function setRealUI(on) {
    realMode = on;
    body.classList.toggle('real', on);
    $('#real-page').hidden = !on;
    $('#notes-info').hidden = !on;
    $('#legend').hidden = !on;
    if (!on) cur = null;
  }
  function openDemo() {
    setRealUI(false);
    $('.reader-title').textContent = 'Morgenlied';
    $('.sheet').setAttribute('aria-label', 'Notenblatt Morgenlied');
    page = 1; total = 3; setPager(1, 3);
  }
  function loadScore(sc, startPage) {
    sc.pages = sc.pages || [];
    var sp = Math.max(0, Math.min(Math.max(0, sc.pages.length - 1), startPage | 0));
    cur = { score: sc, page: sp, fing: null, fmode: '', seq: 0 };
    remember();
    setRealUI(true);
    $('.reader-title').textContent = sc.title || 'Ohne Titel';
    $('.sheet').setAttribute('aria-label', 'Notenblatt ' + (sc.title || ''));
    setPager(sp + 1, Math.max(1, sc.pages.length));
    renderPage();
    loadFingering();
  }
  function openScore(id, startPage, src) {
    fetch('/api/scores/' + encodeURIComponent(id)).then(jsonOf).then(function (sc) {
      loadScore(sc, startPage);
      if (src) openReader(src); else go('reader');
    }).catch(function (e) {
      showToast(e && e.server ? e.message : 'Das Stück konnte nicht geöffnet werden.');
    });
  }

  function renderPage() {
    var pg = cur && cur.score.pages[cur.page], img = $('#real-img');
    if (!pg) { img.removeAttribute('src'); renderOverlay(); return; }
    img.style.aspectRatio = pg.width + ' / ' + pg.height;
    img.alt = 'Notenseite ' + (cur.page + 1) + ' von ' + cur.score.pages.length + ', ' + (cur.score.title || '');
    img.src = pg.image;
    renderOverlay(); applyReal(false);
  }

  function staffOf(pg, idx) {
    for (var i = 0; i < pg.staves.length; i++) if (pg.staves[i].index === idx) return pg.staves[i];
    return null;
  }
  function unitOf(pg, st) {
    return st && st.bottom > st.top ? (st.bottom - st.top) / 4 : pg.width / 150;
  }
  /* Notenköpfe, die fast übereinander stehen (Akkord), gruppieren */
  function clusters(pg) {
    var out = [], by = {};
    (pg.notes || []).forEach(function (n) { (by[n.staff] = by[n.staff] || []).push(n); });
    Object.keys(by).forEach(function (k) {
      var st = staffOf(pg, +k), u = unitOf(pg, st), list = by[k].slice().sort(function (a, b) { return a.x - b.x; }), c = null;
      list.forEach(function (n) {
        if (c && Math.abs(n.x - c.x) < u * 1.2) { c.notes.push(n); } else { c = { x: n.x, st: st, u: u, hand: st ? st.hand : 'R', notes: [n] }; out.push(c); }
      });
      out.forEach(function (cl) { cl.notes.sort(function (a, b) { return a.y - b.y; }); });
    });
    return out;
  }

  /* Fingerziffern: eigene Farbe, relativ zum Linienabstand, R über dem System, L darunter, Akkorde gestapelt */
  function buildFingers(pg, fng, svg, on) {
    var out = [], placedBy = {};
    clusters(pg).forEach(function (cl) {
      var u = cl.u, fs = u * 2.6, st = cl.st, last = cl.notes.length - 1;
      var items = cl.notes.filter(function (n) { return fng[n.id] && fng[n.id].finger != null; });
      if (!items.length) return;
      var topY = st ? st.top : cl.notes[0].y - 2 * u, botY = st ? st.bottom : cl.notes[last].y + 2 * u;
      var isL = cl.hand === 'L', base, k;
      /* Ausweichen nur innerhalb desselben Systems */
      var placed = placedBy[st ? st.index : 'x'] = placedBy[st ? st.index : 'x'] || [];
      if (isL) base = Math.max(cl.notes[last].y + u * 1.5, botY + u * 0.8) + fs * 0.75;
      else base = Math.min(cl.notes[0].y - u * 1.5, topY - u * 0.8);
      items.forEach(function (n, i) {
        var yb = isL ? base + i * fs * 1.05 : base - (items.length - 1 - i) * fs * 1.05;
        var x = cl.x, tries = 0, hit;
        function overlaps() {
          return placed.some(function (r) { return x - fs * .4 < r.x1 && x + fs * .4 > r.x0 && yb - fs * .8 < r.y1 && yb + fs * .05 > r.y0; });
        }
        while (overlaps() && tries++ < 8) yb += isL ? fs * 1.05 : -fs * 1.05;
        placed.push({ x0: x - fs * .4, x1: x + fs * .4, y0: yb - fs * .8, y1: yb + fs * .05 });
        var g = document.createElementNS(NS, 'g'), t = document.createElementNS(NS, 'text');
        g.setAttribute('class', 'fing' + (on ? ' on' : ''));
        g.setAttribute('data-note', n.id); g.setAttribute('data-staff', String(n.staff));
        t.setAttribute('x', x.toFixed(1)); t.setAttribute('y', yb.toFixed(1));
        t.setAttribute('font-size', fs.toFixed(1));
        t.setAttribute('stroke-width', (fs * 0.32).toFixed(1));
        t.textContent = String(fng[n.id].finger);
        g.appendChild(t); svg.appendChild(g);
        out.push({ el: g, hand: isL ? 'l' : 'r', x: x });
      });
    });
    return out;
  }

  var fingEls = [];
  function renderOverlay() {
    var svg = $('#real-svg'), pg = cur && cur.score.pages[cur.page];
    svg.innerHTML = ''; fingEls = [];
    if (!pg) { renderMarks(); return; }
    svg.setAttribute('viewBox', '0 0 ' + pg.width + ' ' + pg.height);
    fingEls = buildFingers(pg, cur.fing || {}, svg, false);
    fingEls.sort(function (a, b) { return a.x - b.x; });
    renderMarks();
  }

  function applyReal(instant) {
    var svg = $('#real-svg');
    if (instant) body.classList.add('fx-off');
    svg.getBoundingClientRect(); /* Ausgangszustand festschreiben, damit die Ziffern aufpoppen */
    var k = 0, step = rm() ? 0 : 55;
    fingEls.forEach(function (f) {
      var want = mode !== 'aus' && handOn[f.hand];
      var was = f.el.classList.contains('on');
      if (want !== was) f.el.style.setProperty('--fd', want ? Math.min(k++ * step, 1500) + 'ms' : '0ms');
      f.el.classList.toggle('on', want);
    });
    if (instant) { reflow(body); body.classList.remove('fx-off'); }
  }

  /* Unsichere Noten (Ringe) und Hinweise zu Griffen (Markierungen) */
  function renderMarks() {
    var box = $('#real-marks'), pg = cur && cur.score.pages[cur.page];
    box.innerHTML = '';
    var list = $('#notes-list'), items = [], uncertain = 0;
    list.innerHTML = '';
    if (!pg) { $('#notes-info').hidden = true; return; }
    var fng = cur.fing || {}, seen = {};
    function pos(el, x, y) { el.style.setProperty('--x', (x / pg.width * 100).toFixed(3) + '%'); el.style.setProperty('--y', (y / pg.height * 100).toFixed(3) + '%'); }
    clusters(pg).forEach(function (cl) {
      if (!handOn[cl.hand === 'L' ? 'l' : 'r']) return;
      var iss = null, my = 0;
      cl.notes.forEach(function (n) {
        var f = fng[n.id];
        if (f && (f.issue === 'span' || f.issue === 'count') && !iss) iss = f;
        my += n.y / cl.notes.length;
        if (n.uncertain || (f && f.reason === 'Erkennung unsicher')) {
          uncertain++;
          var b = document.createElement('button');
          b.type = 'button'; b.className = 'ask-ring rq';
          b.setAttribute('aria-label', 'Unsichere Note. Antippen zum Prüfen');
          pos(b, n.x, n.y);
          b.addEventListener('click', function () { openNoteDialog(n); });
          box.appendChild(b);
        }
      });
      if (iss) {
        var key = iss.issue + (iss.reason || '') + Math.round(cl.x / cl.u);
        if (!seen[key]) {
          seen[key] = 1;
          var m = document.createElement('button'), px = cl.x / pg.width, why = iss.reason || (iss.issue === 'count' ? 'Hier fehlen Finger für alle Töne.' : 'Dieser Griff ist sehr weit.');
          m.type = 'button'; m.className = 'ask-ring issue';
          m.setAttribute('aria-label', 'Hinweis zum Griff: ' + why);
          pos(m, cl.x, my);
          m.innerHTML = '<span class="issue-tag" role="note" style="' + (px > .7 ? 'transform:translateX(-85%)' : px < .3 ? 'transform:translateX(-15%)' : '') + '">' + esc(why) + '</span>';
          m.addEventListener('click', function () {
            var was = m.classList.contains('open');
            $$('.ask-ring.issue.open', box).forEach(function (x) { x.classList.remove('open'); });
            if (!was) m.classList.add('open');
          });
          box.appendChild(m);
          if (items.indexOf(why) < 0) items.push(why);
        }
      }
    });
    (cur.score.warnings || []).forEach(function (w) { var li = document.createElement('li'); li.className = 'w'; li.textContent = w; list.appendChild(li); });
    items.forEach(function (w) { var li = document.createElement('li'); li.textContent = w; list.appendChild(li); });
    if (uncertain) {
      var u = document.createElement('li'); u.className = 'w';
      u.textContent = uncertain === 1 ? 'Eine Note ist unsicher und markiert. Bitte tippe sie an.' : uncertain + ' Noten sind unsicher und markiert. Bitte tippe sie an.';
      list.appendChild(u);
    }
    $('#notes-info').hidden = !list.children.length;
  }

  /* Tippen auf den leeren Bereich schließt offene Hinweise */
  document.addEventListener('click', function (e) {
    if (!e.target.closest('.ask-ring.issue')) $$('.ask-ring.issue.open').forEach(function (x) { x.classList.remove('open'); });
  });

  /* Tonhöhe aus der Lage im System schätzen, wenn die Erkennung keine liefert */
  function guessPitch(n, st) {
    if (!st) return 60;
    var u = unitOf(cur.score.pages[cur.page], st), steps = Math.round((st.bottom - n.y) / (u / 2));
    var d = (st.hand === 'L' ? -10 : 2) + steps, offs = [0, 2, 4, 5, 7, 9, 11];
    return Math.max(21, Math.min(108, 60 + 12 * Math.floor(d / 7) + offs[((d % 7) + 7) % 7]));
  }
  function openNoteDialog(n) {
    var pg = cur.score.pages[cur.page];
    noteCtx = { note: n, pitch: n.pitch != null ? n.pitch : guessPitch(n, staffOf(pg, n.staff)) };
    $('#mn-text').textContent = n.pitch != null ? 'Ich bin bei dieser Note nicht ganz sicher. Passt sie so?' : 'Diese Note konnte ich nicht lesen. Welcher Ton ist es? Der Vorschlag kommt aus der Lage im System.';
    $('#n-del').hidden = false;
    drawNote();
    openModal($('#m-note'), '#n-ok');
  }

  /* Fingersatz vom Server holen; Aus/Wenige/Alle und Handprofil steuern die Anfrage */
  function loadFingering() {
    if (!cur) return Promise.resolve();
    var c = cur, seq = ++c.seq, am = mode === 'alle' ? 'all' : 'minimal';
    return fetch('/api/fingering', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ id: c.score.id, profile: profileObj(), mode: am })
    }).then(jsonOf).then(function (f) {
      if (c !== cur || seq !== c.seq) return;
      c.fing = f; c.fmode = am;
      renderOverlay(); applyReal(false);
    }).catch(function (e) {
      if (c === cur && seq === c.seq) showToast(e && e.server ? e.message : 'Die Fingersätze konnten gerade nicht berechnet werden.');
    });
  }
  function onRealMode() {
    var want = mode === 'alle' ? 'all' : 'minimal';
    if (cur && (!cur.fing || (mode !== 'aus' && cur.fmode !== want))) loadFingering(); else applyReal(false);
  }


  /* ---------- Drucken: alle Seiten mit den sichtbaren Fingerziffern ---------- */
  var printBusy = false;
  $('#print').addEventListener('click', function () {
    if (!realMode || !cur) { showToast('Drucken geht bei deinen eigenen Noten. Das Beispiel ist nur zum Ansehen.'); return; }
    if (printBusy) return;
    printBusy = true;
    var c = cur, pre = Promise.resolve();
    if (mode !== 'aus' && !c.fing) pre = loadFingering();
    pre.then(function () {
      if (mode !== 'aus' && !c.fing) throw new Error('Fingersätze fehlen');
      var area = $('#print-area'), waits = [];
      area.innerHTML = '';
      c.score.pages.forEach(function (pg) {
        var wrap = document.createElement('div'), im = new Image(), svg = document.createElementNS(NS, 'svg');
        wrap.className = 'print-page';
        wrap.style.setProperty('--ar', (pg.width / pg.height).toFixed(5));
        im.alt = ''; im.className = 'real-img';
        waits.push(new Promise(function (res) { im.onload = im.onerror = res; }));
        im.src = pg.image;
        svg.setAttribute('class', 'real-svg'); svg.setAttribute('viewBox', '0 0 ' + pg.width + ' ' + pg.height);
        svg.setAttribute('aria-hidden', 'true');
        if (mode !== 'aus') {
          buildFingers(pg, c.fing || {}, svg, true).forEach(function (f) { if (!handOn[f.hand]) f.el.remove(); });
        }
        wrap.appendChild(im); wrap.appendChild(svg); area.appendChild(wrap);
      });
      return Promise.all(waits);
    }).then(function () {
      body.classList.add('printing');
      printBusy = false;
      setTimeout(function () { window.print(); }, 50);
    }).catch(function () {
      printBusy = false;
      showToast('Drucken hat nicht geklappt. Bitte versuche es noch einmal.');
    });
  });
  window.addEventListener('afterprint', function () { body.classList.remove('printing'); $('#print-area').innerHTML = ''; });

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
  /* Echter Ablauf (Server erreichbar): Texte */
  var flowReal = false, flowAbort = null, flowResult = null;
  var REAL_DOTS = ['Auswahl', 'Erkennen', 'Fertig'];
  var DEMO_NOTE = $('#demo-note-t').textContent;
  function realText(kind, n) {
    if (n === 1) return kind === 'foto'
      ? ['Fotografiere deine Noten', 'Lege die Noten flach hin, mit gutem Licht. Halte das iPad ruhig darüber.', '']
      : ['Wähle deine Noten aus', 'Ein PDF oder ein Foto von gedruckten Noten.', ''];
    if (n === 2) return ['Ich lese deine Noten …', 'Das dauert einen Moment.', ''];
    var w = flowResult && flowResult.warnings && flowResult.warnings[0];
    return ['Fertig!', 'Deine Noten sind bereit. Die Fingersätze habe ich schon vorgeschlagen.' + (w ? ' Hinweis: ' + w : ''), 'Noten ansehen'];
  }
  var CHIPS = ['Violinschlüssel erkannt', 'Bassschlüssel erkannt', 'Taktart 4/4', '4 Takte gefunden'];

  function openFlow(kind) {
    flowKind = kind; flowFocus = document.activeElement;
    flowReal = apiOK; flowResult = null;
    flowEl.dataset.kind = kind;
    if (flowReal) flowEl.dataset.real = '1'; else delete flowEl.dataset.real;
    var T = TEXTS[kind], dots = flowReal ? REAL_DOTS : T.dots;
    $$('#dots .dot span').forEach(function (s, i) { s.textContent = dots[i]; });
    $('#demo-note-t').textContent = flowReal ? 'Deine Noten bleiben bei dir zu Hause. Nichts geht ins Internet.' : DEMO_NOTE;
    $('#flow-cta').hidden = false;
    flowEl.hidden = false; reflow(flowEl);
    body.classList.add('no-scroll');
    flowEl.classList.add('open');
    setStep(1);
  }

  function setStep(n, err) {
    stopFlowTimers();
    flowStep = n;
    var T = flowReal ? realText(flowKind, n) : TEXTS[flowKind][n], cta = $('#flow-cta');
    if (flowReal && err) T = ['Das hat leider nicht geklappt', err, ''];
    $('#flow-pick').hidden = !(flowReal && n === 1);
    cta.hidden = flowReal && n === 1;
    $('#flow-sub').classList.toggle('flow-err', !!err);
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
      if (flowReal) $(flowKind === 'pdf' ? '#pick-file' : '#pick-cam').focus({ preventScroll: true });
      else {
        if (flowKind === 'foto') sched(function () { finder.classList.add('locked'); }, 1500);
        cta.focus({ preventScroll: true });
      }
    } else if (n === 2) {
      stage.classList.add('scan');
      var found = $('#found');
      sched(function () { $('.r1', photo).classList.add('on'); }, 1100);
      sched(function () { $('.r2', photo).classList.add('on'); }, 2300);
      if (flowReal) {
        ['Seite wird vorbereitet …', 'Notenlinien suchen …', 'Noten lesen …', 'Gleich fertig …'].forEach(function (t, i) {
          if (i) sched(function () { $('#flow-sub').textContent = t; }, i * 2200);
        });
        return;
      }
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

  /* Datei wählen / Foto aufnehmen -> Erkennung auf dem Server */
  function readJsonErr(e) {
    if (e && e.server) return e.message;
    return 'Mano erreicht den Notenspeicher gerade nicht. Ist das iPad im richtigen WLAN?';
  }
  function startUpload(file) {
    if (!file) return;
    setStep(2);
    var t0 = Date.now(), ctl = flowAbort = new AbortController();
    fetch('/api/recognize', {
      method: 'POST', signal: ctl.signal,
      headers: { 'X-Filename': encodeURIComponent(file.name || 'foto.jpg'), 'Content-Type': file.type || 'application/octet-stream' },
      body: file
    }).then(jsonOf).then(function (sc) {
      if (ctl.signal.aborted) return;
      setTimeout(function () {
        if (ctl.signal.aborted) return;
        flowResult = sc; setStep(3);
      }, Math.max(0, 1800 - (Date.now() - t0)));
    }).catch(function (e) {
      if (ctl.signal.aborted) return;
      setStep(1, readJsonErr(e));
    });
  }
  [['#pick-cam', '#in-cam'], ['#pick-file', '#in-file']].forEach(function (pr) {
    var inp = $(pr[1]);
    $(pr[0]).addEventListener('click', function () { inp.click(); });
    inp.addEventListener('change', function () {
      var f = inp.files && inp.files[0]; inp.value = '';
      if (!f) return;
      if (!/^(application\/pdf|image\/(jpeg|png))$/.test(f.type) && !/\.(pdf|jpe?g|png)$/i.test(f.name || '')) {
        setStep(1, 'Diese Datei kann ich nicht lesen. Bitte nimm ein PDF oder ein Foto (JPEG oder PNG).');
        return;
      }
      startUpload(f);
    });
  });

  $('#flow-cta').addEventListener('click', function () {
    if (flowReal) { if (flowStep === 3) finishFlow(); return; }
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
    if (flowAbort) { flowAbort.abort(); flowAbort = null; }
    flowEl.classList.remove('open');
    body.classList.remove('no-scroll');
    setTimeout(function () { flowEl.hidden = true; }, rm() ? 0 : 480);
    if (!keepFocus && flowFocus && flowFocus.focus) flowFocus.focus();
  }
  function finishFlow() {
    if (flowReal && flowResult) { loadScore(flowResult); refreshScores(); }
    else openDemo();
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
