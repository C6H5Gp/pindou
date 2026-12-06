/* 界面逻辑：预设缩略图、传图、参数、生成、导出 */
(function () {
  'use strict';

  var C = window.PindouCore;
  var $ = function (id) { return document.getElementById(id); };

  var PRESETS = [
    'penguin_50', 'penguin_50_v2', 'penguin_50_v3', 'penguin_50_v4', 'penguin_50_v5',
    'penguin_80', 'cat_100', 'cat_100_v2', 'arch_50', 'sketch_100'
  ];

  var state = {
    mode: 'preset',
    preset: 'penguin_50.txt',
    imageData: null,
    imageName: '',
    result: null,
    busy: false
  };

  function toast(msg, isError) {
    var el = $('toast');
    el.textContent = msg;
    el.className = 'toast on' + (isError ? ' err' : '');
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.className = 'toast'; }, isError ? 4200 : 2000);
  }

  function canvasToDataURL(cv) { return cv.toDataURL('image/png'); }

  // ---------------- 初始化 ----------------
  function initBrands() {
    var sel = $('brand');
    sel.innerHTML = C.BRANDS.map(function (b) {
      return '<option' + (b === C.DEFAULT_BRAND ? ' selected' : '') + '>' + b + '</option>';
    }).join('');
  }

  async function buildPresets() {
    var box = $('presets');
    box.innerHTML = '<div class="sub">加载中…</div>';
    var frag = document.createDocumentFragment();
    for (var i = 0; i < PRESETS.length; i++) {
      var name = PRESETS[i];
      try {
        var text = await C.readText(name + '.txt');
        var grid = C.Grid.fromText(text);
        var art = C.renderArtCanvas(grid, Math.max(1, Math.floor(150 / Math.max(grid.width, grid.height))));
        var btn = document.createElement('button');
        btn.className = 'preset' + (name + '.txt' === state.preset ? ' active' : '');
        btn.dataset.file = name + '.txt';
        btn.dataset.size = grid.width + 'x' + grid.height;
        btn.dataset.title = name;
        btn.innerHTML = '<img alt=""><b>' + name + '</b><span>' + grid.width + '×' + grid.height +
          ' · ' + grid.total() + ' 颗</span>';
        btn.querySelector('img').src = canvasToDataURL(art);
        btn.addEventListener('click', function () { pickPreset(this); });
        frag.appendChild(btn);
      } catch (e) {
        console.error(name, e);
      }
    }
    box.innerHTML = '';
    box.appendChild(frag);
    var active = box.querySelector('.preset.active') || box.querySelector('.preset');
    if (active) pickPreset(active);
  }

  function pickPreset(btn) {
    var all = document.querySelectorAll('.preset');
    for (var i = 0; i < all.length; i++) all[i].classList.remove('active');
    btn.classList.add('active');
    state.mode = 'preset';
    state.preset = btn.dataset.file;
    $('size').value = btn.dataset.size;
    $('title').value = btn.dataset.title;
    switchTab('preset');
  }

  function switchTab(name) {
    state.mode = name === 'upload' ? 'upload' : 'preset';
    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) tabs[i].classList.toggle('active', tabs[i].dataset.tab === name);
    $('pane-preset').style.display = name === 'preset' ? '' : 'none';
    $('pane-upload').style.display = name === 'upload' ? '' : 'none';
    $('colorsField').style.display = name === 'upload' ? '' : 'none';
  }

  // ---------------- 选图 ----------------
  function handleFile(file) {
    if (!file) return;
    var img = new Image();
    var url = URL.createObjectURL(file);
    img.onload = function () {
      var maxSide = 1600;
      var scale = Math.min(1, maxSide / Math.max(img.width, img.height));
      var w = Math.max(1, Math.round(img.width * scale));
      var h = Math.max(1, Math.round(img.height * scale));
      var cv = document.createElement('canvas');
      cv.width = w; cv.height = h;
      var ctx = cv.getContext('2d');
      ctx.drawImage(img, 0, 0, w, h);
      state.imageData = ctx.getImageData(0, 0, w, h);
      state.imageName = file.name || 'photo';
      state.mode = 'upload';
      switchTab('upload');
      $('fileInfo').textContent = '已选：' + state.imageName + '（' + img.width + '×' + img.height +
        ' → ' + w + '×' + h + '）';
      $('title').value = state.imageName.replace(/\.[^.]+$/, '').slice(0, 30) || '拼豆图纸';
      $('size').value = '50x50';
      URL.revokeObjectURL(url);
      toast('图片已载入，点「生成图纸」');
    };
    img.onerror = function () { toast('这张图打不开，换一张试试', true); URL.revokeObjectURL(url); };
    img.src = url;
  }

  // ---------------- 生成 ----------------
  async function generate() {
    if (state.busy) return;
    state.busy = true;
    var btn = $('go');
    btn.disabled = true;
    btn.textContent = '生成中…';
    try {
      var brand = $('brand').value;
      var sizeSpec = $('size').value.trim();
      var group = 5;
      var grid;

      if (state.mode === 'upload' && state.imageData) {
        grid = C.fromImage(state.imageData, {
          size: sizeSpec || '50x50',
          brand: brand,
          group: group,
          colors: parseInt($('colors').value, 10),
          fit: $('fit').value,
          bg: 'auto',
          alphaThreshold: 0.5,
          clean: true
        });
      } else {
        var text = await C.readText(state.preset);
        var base = C.Grid.fromText(text);
        if (base.brand !== brand) base = new C.Grid(base.width, base.height, base.cells, base.group, brand);
        var want = sizeSpec ? C.parseSize(sizeSpec) : [base.width, base.height];
        grid = (want[0] === base.width && want[1] === base.height)
          ? base
          : base.resized([want[0], want[1]], 'auto', true);
      }

      var cell = parseInt($('cell').value, 10) || 0;
      var board = parseInt($('board').value, 10) || 0;
      var title = ($('title').value || '拼豆图纸').slice(0, 40);

      var chart = C.renderChart(grid, { title: title, cell: cell || null, board: board || null });
      var product = C.renderProduct(grid, { title: title });
      var preview = C.renderPreview(grid, 800);

      state.result = {
        grid: grid,
        title: title,
        slug: C.slug(state.mode === 'preset' ? state.preset.replace(/\.txt$/, '') : state.imageName),
        chart: chart, product: product, preview: preview
      };

      renderResult(grid, title, chart, product);
      btn.textContent = '重新生成';
      $('save').disabled = false;
      toast('完成：' + grid.width + '×' + grid.height + '，' + grid.total() + ' 颗');
    } catch (e) {
      console.error(e);
      toast('生成失败：' + (e && e.message ? e.message : e), true);
      btn.textContent = '生成图纸';
    } finally {
      state.busy = false;
      btn.disabled = false;
    }
  }

  function renderResult(grid, title, chart, product) {
    var shots = $('shots');
    shots.innerHTML = '';
    [
      { cv: chart, cap: '图纸 ' + chart.width + '×' + chart.height },
      { cv: product, cap: '成品图' }
    ].forEach(function (item) {
      var fig = document.createElement('figure');
      var img = document.createElement('img');
      img.src = canvasToDataURL(item.cv);
      var cap = document.createElement('figcaption');
      cap.textContent = item.cap;
      fig.appendChild(img);
      fig.appendChild(cap);
      shots.appendChild(fig);
    });

    var counts = grid.counts();
    var codes = grid.allCodes();
    $('summary').textContent = title + ' · ' + grid.width + '×' + grid.height + ' · ' +
      grid.total() + ' 颗 · ' + codes.length + ' 色 · 色号 ' + grid.brand;

    var brands = C.BRANDS.filter(function (b) { return b !== grid.brand; });
    var html = '<thead><tr><th>颜色</th><th>' + grid.brand + '</th>' +
      brands.map(function (b) { return '<th>' + b + '</th>'; }).join('') +
      '<th class="num">用量</th></tr></thead><tbody>';
    codes.forEach(function (code) {
      var cross = C.crossRef(code, grid.brand);
      html += '<tr><td><span class="sw" style="background:' + grid.hexOf(code) + '"></span>' +
        C.nameOf(code, grid.hexOf(code)) + '</td><td>' + code + '</td>' +
        brands.map(function (b) {
          var info = cross[b];
          return '<td>' + info.code + (info.approx && info.code !== '—' ? '~' : '') + '</td>';
        }).join('') +
        '<td class="num">' + counts[code] + '</td></tr>';
    });
    html += '</tbody>';
    $('codes').innerHTML = html;
    $('result').className = 'card result on';
  }

  // ---------------- 保存 ----------------
  function saveBlob(name, mime, dataUrlOrText, isText) {
    var bridge = window.Pindou;
    if (bridge && bridge.save) {
      try {
        var res = bridge.save(name, mime, isText ? dataUrlOrText : dataUrlOrText);
        if (res && res.indexOf('ERR') === 0) { toast(res.slice(4), true); return false; }
        return true;
      } catch (e) {
        toast('保存失败：' + e, true);
        return false;
      }
    }
    // 非安卓环境（浏览器里调试）用 a.download
    var a = document.createElement('a');
    a.href = isText
      ? URL.createObjectURL(new Blob([dataUrlOrText], { type: mime + ';charset=utf-8' }))
      : dataUrlOrText;
    a.download = name;
    document.body.appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
    return true;
  }

  function saveAll() {
    var r = state.result;
    if (!r) return;
    var grid = r.grid;
    var stem = r.slug + '_' + grid.width + 'x' + grid.height + '_' + grid.digest();
    var ok = 0, fail = 0;

    function put(name, mime, payload, isText) {
      if (saveBlob(name, mime, payload, isText)) ok++; else fail++;
    }

    put(stem + '_chart.png', 'image/png', canvasToDataURL(r.chart), false);
    put(stem + '_product.png', 'image/png', canvasToDataURL(r.product), false);
    put(stem + '_preview.png', 'image/png', canvasToDataURL(r.preview), false);
    put(stem + '_codes.csv', 'text/csv', '\ufeff' + C.buildCsv(grid), true);
    put(stem + '.txt', 'text/plain', grid.toText(), true);
    put(stem + '.json', 'application/json', JSON.stringify(C.buildJson(grid, { title: r.title }), null, 2), true);

    var tile = parseInt($('tile').value, 10) || 0;
    if (tile > 0 && tile < Math.max(grid.width, grid.height)) {
      var cols = Math.ceil(grid.width / tile), rows = Math.ceil(grid.height / tile), n = 0;
      for (var ry = 0; ry < rows; ry++) {
        for (var rx = 0; rx < cols; rx++) {
          n++;
          var ox = rx * tile, oy = ry * tile;
          var w = Math.min(tile, grid.width - ox), h = Math.min(tile, grid.height - oy);
          var sub = new C.Grid(w, h, grid.cells.slice(oy, oy + h).map(function (row) {
            return row.slice(ox, ox + w);
          }), grid.group, grid.brand);
          var x0 = C.groupLabel(Math.floor(ox / grid.group));
          var x1 = C.groupLabel(Math.floor((ox + w - 1) / grid.group));
          var y0 = Math.floor(oy / grid.group) + 1;
          var y1 = Math.floor((oy + h - 1) / grid.group) + 1;
          var cv = C.renderChart(sub, {
            title: r.title + '  ' + n + '/' + (cols * rows) + '  列 ' + x0 + '–' + x1 + ' · 行 ' + y0 + '–' + y1,
            cell: 30,
            label: 'auto',
            origin: [ox, oy],
            fullSize: [grid.width, grid.height]
          });
          put(stem + '_p' + n + '_' + x0 + y0 + '-' + x1 + y1 + '.png', 'image/png', canvasToDataURL(cv), false);
        }
      }
    }

    toast(fail === 0 ? ('已保存 ' + ok + ' 个文件到 Download/Pindou') : ('成功 ' + ok + '，失败 ' + fail), fail !== 0);
  }

  // ---------------- 事件 ----------------
  async function init() {
    initBrands();

    var tabs = document.querySelectorAll('.tab');
    for (var i = 0; i < tabs.length; i++) {
      tabs[i].addEventListener('click', function () { switchTab(this.dataset.tab); });
    }
    $('file').addEventListener('change', function (e) { handleFile(e.target.files[0]); });
    $('colors').addEventListener('input', function (e) { $('colorsOut').textContent = e.target.value; });
    $('go').addEventListener('click', generate);
    $('save').addEventListener('click', saveAll);
    switchTab('preset');

    try {
      await C.loadAll('');
    } catch (e) {
      toast('色卡加载失败：' + (e && e.message ? e.message : e), true);
      return;
    }
    buildPresets();
  }

  // 色卡是异步加载的，预设缩略图不依赖色卡，先出图
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
