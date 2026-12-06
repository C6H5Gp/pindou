const $ = (sel) => document.querySelector(sel);

const state = {
  mode: 'preset',
  preset: null,
  image: null,
  busy: false,
};

function toast(msg, isError = false) {
  const el = $('#toast');
  el.textContent = msg;
  el.className = 'toast' + (isError ? ' err' : '');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => el.classList.add('hidden'), isError ? 4200 : 2200);
}

async function api(path, body) {
  const opt = body
    ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}
    : {};
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), 90000);
  try {
    const res = await fetch(path, {...opt, signal: ctrl.signal});
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.error || `请求失败 ${res.status}`);
    return data;
  } finally {
    clearTimeout(timer);
  }
}

async function checkHealth() {
  try {
    await api('/api/health');
    $('#status').className = 'dot ok';
  } catch {
    $('#status').className = 'dot bad';
  }
}

async function loadBrands() {
  const data = await api('/api/brands');
  const sel = $('#brand');
  sel.innerHTML = data.brands.map((b) => `<option ${b === data.default ? 'selected' : ''}>${b}</option>`).join('');
}

async function loadPresets() {
  const box = $('#presets');
  try {
    const data = await api('/api/presets');
    if (!data.presets.length) {
      box.innerHTML = '<p class="hint">还没有预设网格（presets/*.txt）</p>';
      return;
    }
    box.innerHTML = data.presets.map((p) => `
      <button class="preset" data-file="${p.file}" data-size="${p.size}" data-title="${p.title}">
        <img src="${p.thumb}" alt="${p.title}" loading="lazy">
        <b>${p.title}</b>
        <span>${p.size} · ${p.total} 颗</span>
      </button>`).join('');
    box.querySelectorAll('.preset').forEach((el) => {
      el.addEventListener('click', () => pickPreset(el));
    });
    pickPreset(box.querySelector('.preset'));
  } catch (e) {
    box.innerHTML = `<p class="hint">加载预设失败：${e.message}</p>`;
  }
}

function pickPreset(el) {
  document.querySelectorAll('.preset').forEach((p) => p.classList.remove('active'));
  el.classList.add('active');
  state.mode = 'preset';
  state.preset = el.dataset.file;
  $('#size').value = el.dataset.size;
  $('#title').value = el.dataset.title;
}

function switchTab(name) {
  state.mode = name === 'upload' ? 'upload' : 'preset';
  document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t.dataset.tab === name));
  $('#pane-preset').classList.toggle('hidden', name !== 'preset');
  $('#pane-upload').classList.toggle('hidden', name !== 'upload');
}

function wireUpload() {
  const input = $('#file');
  const drop = $('#drop');
  const preview = $('#uploadPreview');

  const read = (file) => {
    if (!file) return;
    if (!file.type.startsWith('image/')) return toast('请选图片文件', true);
    if (file.size > 8 * 1024 * 1024) return toast('图片超过 8MB', true);
    const reader = new FileReader();
    reader.onload = () => {
      state.image = reader.result;
      preview.src = reader.result;
      preview.classList.remove('hidden');
      $('#dropText').textContent = file.name;
      if (!$('#title').value || $('#title').value === '拼豆图纸') {
        $('#title').value = file.name.replace(/\.[^.]+$/, '').slice(0, 20);
      }
      toast('已选好图片');
    };
    reader.readAsDataURL(file);
  };

  input.addEventListener('change', () => read(input.files[0]));
  drop.addEventListener('click', () => input.click());
  ['dragover', 'dragenter'].forEach((ev) => drop.addEventListener(ev, (e) => {
    e.preventDefault(); drop.classList.add('over');
  }));
  ['dragleave', 'drop'].forEach((ev) => drop.addEventListener(ev, (e) => {
    e.preventDefault(); drop.classList.remove('over');
  }));
  drop.addEventListener('drop', (e) => read(e.dataTransfer.files[0]));
}

function colorRow(c) {
  const cross = Object.entries(c.cross || {}).map(([k, v]) => `${k} ${v}`).join(' · ');
  return `<div class="row">
    <span class="sw" style="background:${c.hex}"></span>
    <div><b>${c.code}</b> <small>${c.name} · ${c.hex}</small>${cross ? `<small>${cross}</small>` : ''}</div>
    <span class="n">${c.count} 颗</span>
  </div>`;
}

function renderResult(data) {
  const job = data.job;
  const url = (name) => `/files/${job}/${name}`;
  $('#meta').innerHTML = [
    `<span class="chip">${data.size}</span>`,
    `<span class="chip">${data.total} 颗</span>`,
    `<span class="chip">${data.colors.length} 色</span>`,
    `<span class="chip">${data.elapsed}s</span>`,
  ].join('');
  $('#preview').src = url('preview.png');
  $('#previewLink').href = url('chart.png');
  $('#downloads').innerHTML = `
    <a href="${url('chart.png')}" download>图纸 PNG</a>
    <a href="${url('product.png')}" download>成品 PNG</a>
    <a href="${url('codes.csv')}" download>色号 CSV</a>
    <a href="${url('grid.txt')}" download>网格 TXT</a>`;
  $('#colors').innerHTML = data.colors.map(colorRow).join('');

  const wrap = $('#tilesWrap');
  if (data.tiles && data.tiles.length) {
    wrap.classList.remove('hidden');
    $('#tiles').innerHTML = data.tiles.map((t) => `
      <a href="${url(t.url)}" target="_blank">
        <img src="${url(t.url)}" loading="lazy" alt="分块">
        <span>列 ${t.cols} · 行 ${t.rows}</span>
      </a>`).join('');
  } else {
    wrap.classList.add('hidden');
  }

  $('#result').classList.remove('hidden');
  $('#result').scrollIntoView({behavior: 'smooth', block: 'start'});
}

async function generate() {
  if (state.busy) return;
  if (state.mode === 'preset' && !state.preset) return toast('先选一个预设', true);
  if (state.mode === 'upload' && !state.image) return toast('先选一张图片', true);

  const btn = $('#go');
  state.busy = true;
  btn.disabled = true;
  btn.textContent = '生成中…';
  try {
    const data = await api('/api/generate', {
      source: {type: state.mode, preset: state.preset},
      image: state.image,
      size: $('#size').value.trim(),
      colors: Number($('#colors').value),
      brand: $('#brand').value,
      fit: $('#fit').value,
      cell: Number($('#cell').value) || 0,
      tile: Number($('#tile').value) || 0,
      title: $('#title').value.trim() || '拼豆图纸',
    });
    renderResult(data);
    toast(`完成：${data.total} 颗，用时 ${data.elapsed}s`);
  } catch (e) {
    toast(e.message, true);
  } finally {
    state.busy = false;
    btn.disabled = false;
    btn.textContent = '生成图纸';
  }
}

function init() {
  checkHealth();
  loadBrands().catch(() => {});
  loadPresets();
  wireUpload();
  document.querySelectorAll('.tab').forEach((t) => t.addEventListener('click', () => switchTab(t.dataset.tab)));
  $('#colors').addEventListener('input', (e) => { $('#colorsOut').textContent = e.target.value; });
  $('#go').addEventListener('click', generate);
}

init();
