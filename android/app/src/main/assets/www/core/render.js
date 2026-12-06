/* 渲染：拼豆图纸（5×5 分组）、成品图、放大预览、透明成品、CSV/TXT
   对应 pindou/render.py；canvas 无字体文件依赖，字号按 cell 比例缩放。 */
(function (global, factory) {
  var api = factory(global.PindouCore || {});
  if (typeof module === 'object' && module.exports) module.exports = api;
  global.PindouCore = Object.assign(global.PindouCore || {}, api);
})(typeof globalThis !== 'undefined' ? globalThis : this, function (core) {
  'use strict';

  var PAPER = '#ffffff';
  var INK = '#181818';
  var MUTED = '#808080';
  var EMPTY_CELL = '#f0f0f0';
  var SYMBOLS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
  var FONT_STACK = '"PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Source Han Sans SC",sans-serif';

  function font(size, weight) {
    return (weight ? weight + ' ' : '') + Math.max(8, Math.round(size)) + 'px ' + FONT_STACK;
  }

  function cellSize(width, height) {
    return Math.max(10, Math.min(44, Math.floor(2600 / (width + 6)), Math.floor(2200 / (height + 6))));
  }

  function textColor(hex) {
    var rgb = core.hexToRgb(hex);
    var lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2];
    if (lum < 105) return '#ffffff';
    if (String(hex).toUpperCase() === '#FFFFFF') return '#c8c8c8';
    return '#1e1e1e';
  }

  function labelMode(grid, cell, requested) {
    if (requested && requested !== 'auto') return requested;
    var longest = 2;
    Object.keys(grid.counts()).forEach(function (c) { longest = Math.max(longest, c.length); });
    return cell >= 22 && longest <= 4 ? 'codes' : 'symbols';
  }

  function groupLabel(index) {
    var s = '';
    var n = index;
    do { s = String.fromCharCode(65 + (n % 26)) + s; n = Math.floor(n / 26) - 1; } while (n >= 0);
    return s;
  }

  function colorName(hex) {
    var rgb = core.hexToRgb(hex);
    var r = rgb[0] / 255, g = rgb[1] / 255, b = rgb[2] / 255;
    var max = Math.max(r, g, b), min = Math.min(r, g, b), v = max, s = max === 0 ? 0 : (max - min) / max;
    var h = 0;
    if (max !== min) {
      var d = max - min;
      if (max === r) h = ((g - b) / d + (g < b ? 6 : 0));
      else if (max === g) h = (b - r) / d + 2;
      else h = (r - g) / d + 4;
      h *= 60;
    }
    if (v < 0.12) return '黑';
    if (s < 0.05) {
      if (v > 0.94) return '白';
      if (v > 0.85) return '米白';
      if (v > 0.6) return '浅灰';
      if (v > 0.3) return '中灰';
      return '深灰';
    }
    var base;
    if (h < 15 || h >= 345) base = '红';
    else if (h < 45) base = '橙';
    else if (h < 70) base = '黄';
    else if (h < 100) base = '黄绿';
    else if (h < 160) base = '绿';
    else if (h < 200) base = '青';
    else if (h < 250) base = '蓝';
    else if (h < 290) base = '紫';
    else if (h < 330) base = '紫红';
    else base = '粉';
    if (v >= 0.88 && s <= 0.22) return '淡' + base;
    if (v <= 0.45) return '深' + base;
    return base;
  }

  function nameOf(code, hex) {
    if (code === 'H1') return '透明';
    return hex ? colorName(hex) : code;
  }

  function isDark(grid) {
    var counts = grid.counts();
    var codes = Object.keys(counts);
    if (!codes.length) return false;
    var darkest = codes.map(function (c) { return core.hexToRgb(grid.hexOf(c)); })
      .sort(function (a, b) { return (a[0] + a[1] + a[2]) - (b[0] + b[1] + b[2]); })[0];
    return (darkest[0] + darkest[1] + darkest[2]) / 3 < 60;
  }

  function notes(grid, codes) {
    var pairs = [];
    var brand = core.brand(grid.brand);
    for (var i = 0; i < codes.length; i++) {
      var alts = brand.alternatives(codes[i], 8);
      if (alts.length) pairs.push(codes[i] + '→' + alts[0][0].code);
      if (pairs.length >= 5) break;
    }
    var out = [];
    if (pairs.length) out.push('近似可替：' + pairs.join('、'));
    if (grid.counts()['H1']) out.push('H1 = 透明豆：透明珠子，照常放，会透出底板颜色（不是空格）。');
    out.push('色号取自 MARD/COCO/漫漫/盼盼/咪小窝 公开色卡；带 ~ 为就近近似，以实物色卡为准。');
    return out;
  }

  function newCanvas(w, h) {
    var cv = document.createElement('canvas');
    cv.width = Math.max(1, Math.ceil(w));
    cv.height = Math.max(1, Math.ceil(h));
    return cv;
  }

  function measure(ctx, text, f) { ctx.font = f; return ctx.measureText(text).width; }

  // ---------------- 图纸 ----------------
  function renderChart(grid, opt) {
    opt = opt || {};
    var cell = opt.cell || cellSize(grid.width, grid.height);
    var mode = labelMode(grid, cell, opt.label);
    var axis = opt.axis !== false;
    var title = opt.title || '拼豆图纸';
    var codes = grid.allCodes();
    var counts = grid.counts();
    // 符号表始终构建：代码放不下时要回退到符号，否则会画出 undefined
    var symbolOf = {};
    codes.forEach(function (c, i) { symbolOf[c] = SYMBOLS[i % SYMBOLS.length]; });

    var k = Math.max(1, cell / 24);
    var fTitle = font(30 * k, '600'), fSub = font(16 * k), fCell = font(Math.max(9, cell * 0.44));
    var fHead = font(17 * k, '600'), fRow = font(18 * k), fSmall = font(14 * k), fAxis = font(13 * k);

    var pad = Math.round(24 * k);
    var axisPad = axis ? Math.round(22 * k) : 0;
    var gw = grid.width * cell, gh = grid.height * cell;
    var gridX = pad + axisPad, gridY = pad + Math.round(42 * k) + axisPad;
    var contentW = gridX + gw + pad;

    var cross = {}, brandNames = core.BRANDS.filter(function (b) { return b !== grid.brand; });
    codes.forEach(function (c) { cross[c] = core.crossRef(c, grid.brand); });

    var scratch = newCanvas(8, 8).getContext('2d');
    var nameW = Math.max.apply(null, codes.map(function (c) {
      return measure(scratch, nameOf(c, grid.hexOf(c)), fRow);
    }).concat([40])) + Math.round(52 * k);
    var codeW = Math.max.apply(null, codes.map(function (c) { return measure(scratch, c, fRow); })
      .concat([measure(scratch, grid.brand, fRow)])) + Math.round(34 * k);
    var brandW = brandNames.map(function (b) {
      var widest = Math.max.apply(null, codes.map(function (c) {
        return measure(scratch, cross[c][b].code, fRow) + (cross[c][b].approx ? 10 : 0);
      }).concat([measure(scratch, b, fHead)]));
      return widest + Math.round(28 * k);
    });
    var countW = measure(scratch, '9999 颗', fRow) + Math.round(30 * k);
    var legendW = nameW + codeW + brandW.reduce(function (a, b) { return a + b; }, 0) + countW;

    var noteLines = notes(grid, codes);
    var noteW = Math.max.apply(null, noteLines.map(function (t) { return measure(scratch, t, fSmall); }));
    var width = Math.ceil(Math.max(contentW, legendW + pad * 2, noteW + pad * 2));
    var rowH = Math.round(30 * k);
    var rowsH = Math.round(46 * k) + codes.length * rowH;
    var height = Math.ceil(gridY + gh + Math.round(34 * k) + rowsH +
      Math.round(22 * k) + Math.round(22 * k) * noteLines.length + pad);

    var cv = newCanvas(width, height);
    var ctx = cv.getContext('2d');
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, width, height);
    ctx.textBaseline = 'middle';

    ctx.fillStyle = INK;
    ctx.font = fTitle;
    ctx.textAlign = 'left';
    ctx.fillText(title, pad, pad + 14);

    ctx.font = fSub;
    ctx.fillStyle = MUTED;
    ctx.textAlign = 'right';
    var sub = opt.fullSize
      ? '（整图 ' + opt.fullSize[0] + '×' + opt.fullSize[1] + ' 的局部）'
      : grid.width + ' × ' + grid.height + ' · ' + grid.total() + ' 颗' +
        (counts['H1'] ? '（含透明豆 ' + counts['H1'] + ' 颗）' : '') +
        ' · 5×5 一组 · 色号 ' + grid.brand;
    ctx.fillText(sub, width - pad, pad + 18);

    ctx.fillStyle = EMPTY_CELL;
    ctx.fillRect(gridX, gridY, gw, gh);

    for (var y = 0; y < grid.height; y++) {
      for (var x = 0; x < grid.width; x++) {
        var code = grid.cells[y][x];
        if (!code) continue;
        var hex = grid.hexOf(code);
        var x0 = gridX + x * cell, y0 = gridY + y * cell;
        ctx.fillStyle = hex;
        ctx.fillRect(x0, y0, cell, cell);
        if (code === 'H1') {
          ctx.fillStyle = '#fafafa';
          ctx.fillRect(x0, y0, cell, cell);
          ctx.fillStyle = '#f1f1f1';
          var half = cell / 2;
          ctx.fillRect(x0, y0, half, half);
          ctx.fillRect(x0 + half, y0 + half, half, half);
          continue;
        }
        if (mode === 'none') continue;
        var text = mode === 'codes' ? code : symbolOf[code];
        ctx.font = fCell;
        if (mode === 'codes' && ctx.measureText(text).width > cell - 3) text = symbolOf[code];
        var fill = textColor(hex);
        if (mode === 'symbols' && String(hex).toUpperCase() === '#FFFFFF') fill = '#969696';
        ctx.fillStyle = fill;
        ctx.textAlign = 'center';
        ctx.fillText(text, x0 + cell / 2, y0 + cell / 2 + 1);
      }
    }

    // 网格线：细线 1px、5 格粗线 2px
    for (var i = 0; i <= grid.width; i++) {
      var gx = gridX + i * cell;
      ctx.beginPath();
      ctx.lineWidth = i % grid.group === 0 ? 2 : 1;
      ctx.strokeStyle = i % grid.group === 0 ? 'rgba(200,200,200,0.73)' : 'rgba(210,210,210,0.37)';
      ctx.moveTo(gx, gridY); ctx.lineTo(gx, gridY + gh);
      ctx.stroke();
    }
    for (var j = 0; j <= grid.height; j++) {
      var gy = gridY + j * cell;
      ctx.beginPath();
      ctx.lineWidth = j % grid.group === 0 ? 2 : 1;
      ctx.strokeStyle = j % grid.group === 0 ? 'rgba(200,200,200,0.73)' : 'rgba(210,210,210,0.37)';
      ctx.moveTo(gridX, gy); ctx.lineTo(gridX + gw, gy);
      ctx.stroke();
    }
    ctx.lineWidth = 3;
    ctx.strokeStyle = isDark(grid) ? '#ffffff' : INK;
    ctx.strokeRect(gridX + 1.5, gridY + 1.5, gw - 3, gh - 3);

    if (opt.board) {
      ctx.strokeStyle = '#d27878';
      ctx.lineWidth = 2;
      for (var bi = opt.board; bi < grid.width; bi += opt.board) {
        ctx.beginPath(); ctx.moveTo(gridX + bi * cell, gridY); ctx.lineTo(gridX + bi * cell, gridY + gh); ctx.stroke();
      }
      for (var bj = opt.board; bj < grid.height; bj += opt.board) {
        ctx.beginPath(); ctx.moveTo(gridX, gridY + bj * cell); ctx.lineTo(gridX + gw, gridY + bj * cell); ctx.stroke();
      }
    }

    if (axis) {
      ctx.font = fAxis;
      ctx.fillStyle = MUTED;
      ctx.textAlign = 'center';
      var origin = opt.origin || [0, 0];
      for (var ai = 0; ai < grid.width; ai += grid.group) {
        var cx = gridX + (ai + grid.group / 2) * cell;
        ctx.fillText(groupLabel(Math.floor((origin[0] + ai) / grid.group)), cx, gridY - Math.round(12 * k));
      }
      for (var aj = 0; aj < grid.height; aj += grid.group) {
        var cy = gridY + (aj + grid.group / 2) * cell;
        ctx.fillText(String(Math.floor((origin[1] + aj) / grid.group) + 1), gridX - Math.round(12 * k), cy);
      }
    }

    // 对照表
    var ly = gridY + gh + Math.round(34 * k);
    ctx.strokeStyle = '#e6e6e6';
    ctx.lineWidth = 1;
    ctx.beginPath(); ctx.moveTo(pad, ly - Math.round(14 * k)); ctx.lineTo(width - pad, ly - Math.round(14 * k)); ctx.stroke();

    var colX = pad;
    ctx.font = fHead;
    ctx.fillStyle = MUTED;
    ctx.textAlign = 'left';
    ctx.fillText('颜色', colX, ly);
    colX += nameW;
    ctx.fillText(grid.brand, colX, ly);
    colX += codeW;
    brandNames.forEach(function (b, bi2) {
      ctx.fillText(b, colX, ly);
      colX += brandW[bi2];
    });
    ctx.fillText('用量', colX, ly);

    var ry = ly + Math.round(46 * k);
    codes.forEach(function (c) {
      var cx0 = pad;
      var hex2 = grid.hexOf(c);
      ctx.fillStyle = hex2;
      ctx.fillRect(cx0, ry - Math.round(11 * k), Math.round(22 * k), Math.round(22 * k));
      ctx.strokeStyle = '#cccccc';
      ctx.lineWidth = 1;
      ctx.strokeRect(cx0 + 0.5, ry - Math.round(11 * k) + 0.5, Math.round(22 * k) - 1, Math.round(22 * k) - 1);
      ctx.fillStyle = INK;
      ctx.font = fRow;
      ctx.textAlign = 'left';
      ctx.fillText(nameOf(c, hex2), cx0 + Math.round(30 * k), ry);

      var bx = cx0 + nameW;
      ctx.fillText(c, bx, ry);
      bx += codeW;
      brandNames.forEach(function (b, bi3) {
        var info = cross[c][b];
        ctx.fillStyle = info.approx ? '#9a6a00' : INK;
        ctx.fillText(info.code + (info.approx && info.code !== '—' ? '~' : ''), bx, ry);
        bx += brandW[bi3];
      });
      ctx.fillStyle = MUTED;
      ctx.fillText(counts[c] + ' 颗', bx, ry);
      ry += rowH;
    });

    ctx.font = fSmall;
    ctx.fillStyle = MUTED;
    ctx.textAlign = 'left';
    var ny = ly + rowsH + Math.round(22 * k);
    noteLines.forEach(function (line) {
      ctx.fillText(line, pad, ny);
      ny += Math.round(22 * k);
    });

    return cv;
  }

  // ---------------- 成品 / 预览 / 透明图 ----------------
  function drawArt(ctx, grid, scale, ox, oy) {
    for (var y = 0; y < grid.height; y++) {
      for (var x = 0; x < grid.width; x++) {
        var code = grid.cells[y][x];
        if (!code || code === 'H1') continue;
        ctx.fillStyle = grid.hexOf(code);
        ctx.fillRect(ox + x * scale, oy + y * scale, scale, scale);
      }
    }
  }

  function renderArtCanvas(grid, scale) {
    scale = scale || Math.max(1, Math.floor(800 / Math.max(grid.width, grid.height)));
    var cv = newCanvas(grid.width * scale, grid.height * scale);
    drawArt(cv.getContext('2d'), grid, scale, 0, 0);
    return cv;
  }

  function renderPreview(grid, size) {
    size = size || 800;
    var cv = newCanvas(size, size);
    var ctx = cv.getContext('2d');
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, size, size);
    ctx.imageSmoothingEnabled = false;
    drawArt(ctx, grid, size / Math.max(grid.width, grid.height), 0, 0);
    return cv;
  }

  function renderProduct(grid, opt) {
    opt = opt || {};
    var title = opt.title || '拼豆图纸';
    var artSize = 760;
    var codes = grid.allCodes();
    var counts = grid.counts();
    var legendW = 320;
    var width = 20 + artSize + 20 + legendW;
    var height = Math.max(artSize + 40, 120 + codes.length * 52);
    var cv = newCanvas(width, height);
    var ctx = cv.getContext('2d');
    ctx.fillStyle = PAPER;
    ctx.fillRect(0, 0, width, height);
    ctx.save();
    ctx.translate(20, 20);
    var inner = newCanvas(artSize, artSize);
    drawArt(inner.getContext('2d'), grid, artSize / Math.max(grid.width, grid.height), 0, 0);
    ctx.drawImage(inner, 0, 0);
    ctx.restore();

    ctx.textAlign = 'left';
    ctx.textBaseline = 'middle';
    ctx.fillStyle = INK;
    ctx.font = font(28, '600');
    ctx.fillText(title, 20 + artSize + 30, 40);
    ctx.font = font(15);
    ctx.fillStyle = MUTED;
    ctx.fillText('拼豆 / 像素画', 20 + artSize + 30, 72);

    codes.forEach(function (code, i) {
      var y = 120 + i * 52;
      var hex = grid.hexOf(code);
      ctx.fillStyle = hex;
      ctx.fillRect(20 + artSize + 30, y, 38, 38);
      ctx.strokeStyle = '#aaaaaa';
      ctx.lineWidth = 1;
      ctx.strokeRect(20 + artSize + 30.5, y + 0.5, 37, 37);
      ctx.fillStyle = INK;
      ctx.font = font(18);
      ctx.fillText(code, 20 + artSize + 80, y + 14);
      ctx.font = font(15);
      ctx.fillStyle = MUTED;
      ctx.fillText((counts[code] || 0) + ' 颗', 20 + artSize + 80, y + 32);
    });
    return cv;
  }

  // ---------------- 数据文件 ----------------
  function slug(text) {
    var s = String(text || '').trim().replace(/[\\/:*?"<>|\s]+/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '');
    return s || 'pattern';
  }

  function buildCsv(grid) {
    var codes = grid.allCodes();
    var counts = grid.counts();
    var brandNames = core.BRANDS.filter(function (b) { return b !== grid.brand; });
    var lines = [['色号', '颜色', 'HEX'].concat(brandNames, ['用量(颗)']).join(',')];
    codes.forEach(function (c) {
      var hex = grid.hexOf(c);
      var row = [c, nameOf(c, hex), hex];
      brandNames.forEach(function (b) {
        var info = core.crossRef(c, grid.brand)[b];
        row.push(info.code + (info.approx && info.code !== '—' ? '~' : ''));
      });
      row.push(counts[c] || 0);
      lines.push(row.join(','));
    });
    lines.push(['合计', '', ''].concat(brandNames.map(function () { return ''; }), [grid.total()]).join(','));
    return lines.join('\r\n') + '\r\n';
  }

  function buildJson(grid, opt) {
    opt = opt || {};
    return {
      title: opt.title || '拼豆图纸',
      size: grid.width + 'x' + grid.height,
      group: grid.group,
      brand: grid.brand,
      digest: grid.digest(),
      total: grid.total(),
      counts: grid.counts(),
      generated_by: 'pindou-android'
    };
  }

  return {
    cellSize: cellSize,
    labelMode: labelMode,
    groupLabel: groupLabel,
    colorName: colorName,
    nameOf: nameOf,
    renderChart: renderChart,
    renderArtCanvas: renderArtCanvas,
    renderPreview: renderPreview,
    renderProduct: renderProduct,
    buildCsv: buildCsv,
    buildJson: buildJson,
    slug: slug
  };
});
