/* The published gallery and a local checkout use the same static files. */
(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const el = (name, className, value) => {
    const node = document.createElement(name);
    if (className) node.className = className;
    if (value !== undefined) node.textContent = value;
    return node;
  };
  const n = value => String(value).padStart(2, '0');
  const release = document.documentElement.dataset.release;
  const revision = '?v=' + release.slice(1);
  const path = (id, suffix = '') => 'shots/' + id + suffix + '.webp' + (suffix ? '' : revision);
  const photos = new Map(PHOTOS.map(photo => [photo.id, photo]));
  const features = ['mid', 'padblusecond', 'readouts', 'spireupper', 'glasshouse', 'courtred', 'spirechoke', 'lastcheck'];
  const first = [
    'mid', 'padblusecond', 'readouts', 'glasshouse', 'padredlast', 'lastcheck', 'spireupper', 'spirechoke',
    'courtred', 'fitbriefred', 'stairgarden', 'terraceblu', 'labnear', 'freight',
    'console', 'padmid', 'fitwatchred', 'padredsecond', 'brookblu', 'padblulast',
    'lobbywide', 'glazing', 'spawnwinred', 'spiresplit', 'north', 'flankview',
    'medbay', 'briefblu', 'chokeblu', 'capture', 'upperwell', 'bridgeglass',
  ];
  const all = first.map(id => photos.get(id)).concat(PHOTOS.filter(photo => !first.includes(photo.id)));
  const areas = ['All', 'Mid', 'IT', 'Choke', 'Sewer', 'Second', 'Approaches', 'Lobby', 'Upper', 'Flank', 'Last', 'Spawns'];
  const label = photo => photo.title + ' · ' + photo.area + ' in Team Fortress 2';
  const grid = byId('grid');
  const viewer = byId('viewer');
  const range = byId('range');
  const before = byId('before');
  const after = byId('after');
  const modes = Array.from(document.querySelectorAll('[data-mode]'));
  const pageSize = 12;
  const title = document.title;
  let slide = 0;
  let selected = 'All';
  let visible = all;
  let count = 0;
  let group = all;
  let index = 0;
  let mode = 'green';
  let from = null;
  let previousTitle = '';
  let cycle = 0;
  let restoreHash = '';
  let cameraTimer, mapTimer, linkTimer;
  let lastWrite = -Infinity;

  function setSlide(step) {
    slide = (slide + step + features.length) % features.length;
    const photo = photos.get(features[slide]);
    const img = byId('scene');
    img.src = path(photo.id);
    img.alt = label(photo);
    byId('slideTitle').textContent = photo.title;
    byId('slideCount').replaceChildren(el('strong', '', n(slide + 1)), '  /  ' + n(features.length));
    byId('compareHero').setAttribute('aria-label', 'Compare ' + photo.title + ' with stock TF2');
  }
  byId('backSlide').onclick = () => setSlide(-1);
  byId('nextSlide').onclick = () => setSlide(1);
  byId('compareHero').onclick = event => open(features[slide], 'stock', all, event.currentTarget);
  byId('slideTitle').onclick = event => open(features[slide], 'green', all, event.currentTarget);

  function tile(photo) {
    const button = el('button', 'tile');
    button.type = 'button';
    button.setAttribute('aria-label', 'View ' + label(photo));
    button.setAttribute('aria-haspopup', 'dialog');
    button.dataset.id = photo.id;
    const frame = el('span', 'photo');
    const img = new Image(768, 432);
    img.loading = 'lazy';
    img.decoding = 'async';
    img.alt = '';
    img.src = 'thumbs/' + photo.id + '.webp' + revision;
    const icon = el('span', 'open');
    icon.innerHTML = '<svg aria-hidden="true"><use href="#expand"/></svg>';
    frame.append(img, icon);
    const row = el('span', 'row');
    row.append(el('span', 'title', photo.title), el('span', 'mono', photo.area));
    button.append(frame, row);
    button.onclick = () => open(photo.id, 'green', visible, button);
    return button;
  }
  function more(focus = false) {
    const start = count;
    count = Math.min(visible.length, start + pageSize);
    const batch = visible.slice(start, count).map(tile);
    grid.append(...batch);
    const remaining = visible.length - count;
    byId('more').hidden = !remaining;
    byId('more').textContent = 'Show ' + Math.min(pageSize, remaining) + ' more views';
    if (focus && batch.length) batch[0].focus({preventScroll: true});
  }
  function filter(area) {
    selected = area;
    visible = selected === 'All' ? all : all.filter(photo => photo.area === selected);
    for (const button of byId('filters').children) {
      button.setAttribute('aria-pressed', String(button.textContent === selected));
    }
    byId('summary').textContent = visible.length + (visible.length === 1 ? ' view' : ' views');
    count = 0;
    grid.replaceChildren();
    more();
  }
  for (const area of areas) {
    const button = el('button', '', area);
    button.type = 'button';
    button.onclick = () => filter(area);
    byId('filters').append(button);
  }
  byId('more').onclick = event => more(event.detail === 0);

  const modeName = () => mode === 'stock' ? 'Stock TF2' : 'Previous build';
  function moveDivider() {
    const pct = range.valueAsNumber;
    byId('stage').style.setProperty('--split', pct + '%');
    const threshold = Math.min(49, 100 * 135 / Math.max(1, byId('stage').clientWidth));
    byId('labelBefore').style.visibility = pct < threshold ? 'hidden' : 'visible';
    byId('labelAfter').style.visibility = pct > 100 - threshold ? 'hidden' : 'visible';
    range.setAttribute('aria-valuetext', pct + '% ' + modeName() + ', ' + (100 - pct) + '% Greenline ' + release);
  }
  range.oninput = moveDivider;
  window.addEventListener('resize', () => { if (viewer.open) moveDivider(); });
  function hint() {
    byId('feedback').classList.add('hint');
    const text = mode === 'green'
      ? 'Choose Stock TF2 to compare this camera with the original map.'
      : 'Drag the divider to compare ' + modeName() + ' with Greenline.';
    byId('feedback').textContent = group.length > 1 ? text + '  Use ← and → to browse.' : text;
  }
  function draw() {
    const photo = group[index];
    const ticket = ++cycle;
    if (mode === 'previous' && !photo.previous) mode = 'stock';
    clearTimeout(cameraTimer);
    byId('manualCopy').hidden = true;
    byId('failure').hidden = true;
    byId('viewTitle').textContent = photo.title;
    byId('viewIndex').textContent = photo.area + '   /   ' + n(index + 1) + ' of ' + n(group.length);
    document.title = photo.title + ' · Greenline';
    byId('openPhoto').href = path(photo.id);
    byId('backView').hidden = byId('nextView').hidden = group.length <= 1;
    byId('previousMode').hidden = !photo.previous;
    for (const button of modes) button.setAttribute('aria-pressed', String(button.dataset.mode === mode));
    const setPhoto = (img, suffix, alt) => {
      const url = path(photo.id, suffix);
      img.alt = alt;
      img.onerror = () => {
        if (cycle === ticket) byId('failure').hidden = false;
      };
      if (img.getAttribute('src') !== url) {
        img.style.visibility = 'hidden';
        img.onload = () => { img.style.visibility = 'visible'; };
        img.src = url;
      } else if (img.complete && !img.naturalWidth) {
        byId('failure').hidden = false;
      }
    };
    setPhoto(after, '', 'Greenline ' + release + ' · ' + label(photo));
    byId('comparison').hidden = mode === 'green';
    if (mode !== 'green') {
      setPhoto(before, '-' + mode, modeName() + ' · ' + label(photo));
      byId('labelBefore').textContent = modeName();
      moveDivider();
    }
    hint();
  }
  function hashFor(photo, active) {
    return '#view/' + photo.id + (active === 'green' ? '' : '/' + active);
  }
  function setHash(push = false) {
    clearTimeout(linkTimer);
    const hash = hashFor(group[index], mode);
    if (location.hash === hash) return;
    // Keep fast key repeats responsive without flooding browser history.
    const delay = 400 - (performance.now() - lastWrite);
    if (!push && delay > 0) {
      linkTimer = setTimeout(() => {
        if (viewer.open) setHash();
      }, Math.ceil(delay));
      return;
    }
    if (push) history.pushState({gallery: true}, '', hash);
    else history.replaceState(history.state, '', hash);
    lastWrite = performance.now();
  }
  function open(id, active, collection, source) {
    if (!viewer.open) {
      from = source;
      restoreHash = source ? location.hash : '#gallery';
      previousTitle = document.title;
      viewer.showModal();
    }
    group = collection;
    index = group.findIndex(photo => photo.id === id);
    mode = active;
    range.value = '50';
    draw();
    setHash(Boolean(source));
  }
  function advance(delta) {
    index = (index + delta + group.length) % group.length;
    draw();
    setHash();
  }
  function dismiss() {
    if (!viewer.open) return;
    clearTimeout(linkTimer);
    viewer.close();
    ++cycle;
    clearTimeout(cameraTimer);
    document.title = previousTitle || title;
    if (from && from.isConnected) from.focus({preventScroll: true});
    from = null;
  }
  function close() {
    clearTimeout(linkTimer);
    if (history.state?.gallery) {
      history.back();
    } else {
      history.replaceState(null, '', restoreHash || '#gallery');
      dismiss();
      if (location.hash === '#gallery') byId('gallery').scrollIntoView({behavior: 'instant'});
    }
  }
  function followHash() {
    const match = /^#view\/([a-z0-9]+)(?:\/(stock|previous))?$/.exec(location.hash);
    if (match && photos.has(match[1])) open(match[1], match[2] || 'green', all, null);
    else dismiss();
  }
  viewer.oncancel = event => { event.preventDefault(); close(); };
  viewer.onclick = event => { if (event.target === viewer) close(); };
  byId('exitView').onclick = close;
  byId('backView').onclick = () => advance(-1);
  byId('nextView').onclick = () => advance(1);
  for (const button of modes) {
    button.onclick = () => {
      mode = button.dataset.mode;
      if (range.value === '0' || range.value === '100') range.value = '50';
      draw();
      setHash();
    };
  }
  viewer.addEventListener('keydown', event => {
    if (event.target.matches('input') || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key === 'ArrowRight' || event.key === 'ArrowLeft') {
      event.preventDefault();
      advance(event.key === 'ArrowRight' ? 1 : -1);
    }
  });
  window.addEventListener('hashchange', followHash);

  async function copy(value) {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch { return false; }
  }
  async function copyView(value, success) {
    const ticket = cycle;
    const copied = await copy(value);
    if (ticket !== cycle) return;
    clearTimeout(cameraTimer);
    const field = byId('manualCopy');
    field.hidden = copied;
    if (!copied) {
      field.value = value;
      field.focus();
      field.select();
    }
    byId('feedback').classList.remove('hint');
    byId('feedback').textContent = copied ? success : 'Copy the selected text below.';
    if (copied) cameraTimer = setTimeout(hint, 4200);
  }
  // F7 hides moving models. The five pad photos were taken with them back on.
  function cameraCommand(photo) {
    return photo.camera + (photo.id.startsWith('pad') ? '; r_drawothermodels 1; r_shadows 1' : '');
  }
  byId('copyCamera').onclick = () => copyView(cameraCommand(group[index]),
    'Camera copied. In the Greenline profile, use F7 as Soldier, then paste into the F10 console.');
  byId('copyLink').onclick = () => copyView('https://volty13.github.io/greenline/' + hashFor(group[index], mode),
    'Public link copied.');
  byId('copyMap').onclick = async () => {
    const field = document.querySelector('.cmd code');
    const copied = await copy(field.textContent);
    if (!copied) {
      const selection = window.getSelection();
      selection.selectAllChildren(field);
    }
    byId('copyResult').textContent = copied ? 'Command copied.' : 'Copy the selected command.';
    clearTimeout(mapTimer);
    mapTimer = setTimeout(() => { byId('copyResult').textContent = ''; }, 3500);
  };

  filter('All');
  setSlide(0);
  document.body.classList.add('ready');
  followHash();
})();
