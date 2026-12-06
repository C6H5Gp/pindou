/* 图片 → 网格：去底、贴合、面积平均、Lab k-means、归到品牌色、去孤立点
   （对应 grid.py 的 _strip_background/_fit_canvas/_cells_from_canvas/_kmeans/_quantize_to_brand/_clean_isolated） */
(function (global, factory) {
  var api = factory(global.PindouCore || {});
  if (typeof module === 'object' && module.exports) module.exports = api;
  global.PindouCore = Object.assign(global.PindouCore || {}, api);
})(typeof globalThis !== 'undefined' ? globalThis : this, function (core) {
  'use strict';

  var TOL = 26;
  var ALPHA_CUT = 8;

  function toFloatImage(imageData) {
    var w = imageData.width, h = imageData.height, src = imageData.data;
    var d = new Float32Array(w * h * 4);
    for (var i = 0; i < src.length; i++) d[i] = src[i];
    return { w: w, h: h, d: d };
  }

  function stripBackground(img, bg) {
    if (bg === 'none') return img;
    var w = img.w, h = img.h, d = img.d, i;
    var minA = 255;
    for (i = 3; i < d.length; i += 4) if (d[i] < minA) minA = d[i];
    if (minA < 250) return img;                       // 已有透明通道，不再猜底

    var key = [0, 0, 0];
    if (bg === 'auto') {
      var corners = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]].map(function (p) {
        var o = (p[1] * w + p[0]) * 4;
        return [d[o], d[o + 1], d[o + 2]];
      });
      for (var c = 0; c < 3; c++) {
        var vals = corners.map(function (v) { return v[c]; });
        if (Math.max.apply(null, vals) - Math.min.apply(null, vals) > 12) return img;
        key[c] = (vals[0] + vals[1] + vals[2] + vals[3]) / 4;
        if (key[c] < 200) return img;
      }
    } else if (bg === 'white') {
      key = [255, 255, 255];
    } else {
      throw new Error('未知底色模式: ' + bg);
    }

    var mask = new Uint8Array(w * h);
    for (var p = 0; p < w * h; p++) {
      var o = p * 4;
      var diff = Math.max(Math.abs(d[o] - key[0]), Math.abs(d[o + 1] - key[1]), Math.abs(d[o + 2] - key[2]));
      if (diff <= TOL) mask[p] = 1;
    }
    // 从四边泛洪，只去掉与边缘连通的底色
    var seen = new Uint8Array(w * h);
    var queue = [];
    for (var x = 0; x < w; x++) {
      if (mask[x]) { seen[x] = 1; queue.push(x); }
      var bi = (h - 1) * w + x;
      if (mask[bi] && !seen[bi]) { seen[bi] = 1; queue.push(bi); }
    }
    for (var y = 0; y < h; y++) {
      var li = y * w;
      if (mask[li] && !seen[li]) { seen[li] = 1; queue.push(li); }
      var ri = y * w + w - 1;
      if (mask[ri] && !seen[ri]) { seen[ri] = 1; queue.push(ri); }
    }
    for (var qi = 0; qi < queue.length; qi++) {
      var idx = queue[qi], qx = idx % w, qy = (idx - qx) / w;
      var nbrs = [];
      if (qy > 0) nbrs.push(idx - w);
      if (qy < h - 1) nbrs.push(idx + w);
      if (qx > 0) nbrs.push(idx - 1);
      if (qx < w - 1) nbrs.push(idx + 1);
      for (var n = 0; n < nbrs.length; n++) {
        var ni = nbrs[n];
        if (mask[ni] && !seen[ni]) { seen[ni] = 1; queue.push(ni); }
      }
    }
    var out = { w: w, h: h, d: Float32Array.from(d) };
    for (var s = 0; s < w * h; s++) if (seen[s]) out.d[s * 4 + 3] = 0;
    return out;
  }

  function resizeBox(img, nw, nh) {
    var out = new Float32Array(nw * nh * 4);
    for (var y = 0; y < nh; y++) {
      var y0 = Math.floor(y * img.h / nh);
      var y1 = Math.max(y0 + 1, Math.floor((y + 1) * img.h / nh));
      if (y1 > img.h) y1 = img.h;
      for (var x = 0; x < nw; x++) {
        var x0 = Math.floor(x * img.w / nw);
        var x1 = Math.max(x0 + 1, Math.floor((x + 1) * img.w / nw));
        if (x1 > img.w) x1 = img.w;
        var sum = [0, 0, 0, 0], n = 0;
        for (var yy = y0; yy < y1; yy++) {
          for (var xx = x0; xx < x1; xx++) {
            var o = (yy * img.w + xx) * 4;
            sum[0] += img.d[o]; sum[1] += img.d[o + 1]; sum[2] += img.d[o + 2]; sum[3] += img.d[o + 3];
            n++;
          }
        }
        var t = (y * nw + x) * 4;
        out[t] = sum[0] / n; out[t + 1] = sum[1] / n; out[t + 2] = sum[2] / n; out[t + 3] = sum[3] / n;
      }
    }
    return { w: nw, h: nh, d: out };
  }

  function fitCanvas(img, tw, th, fit) {
    var minX = img.w, minY = img.h, maxX = -1, maxY = -1;
    for (var y = 0; y < img.h; y++) {
      for (var x = 0; x < img.w; x++) {
        if (img.d[(y * img.w + x) * 4 + 3] > ALPHA_CUT) {
          if (x < minX) minX = x;
          if (x > maxX) maxX = x;
          if (y < minY) minY = y;
          if (y > maxY) maxY = y;
        }
      }
    }
    if (maxX < 0) throw new Error('图片全透明，没有可转换的内容');
    var cw = maxX - minX + 1, ch = maxY - minY + 1;
    var cropped = { w: cw, h: ch, d: new Float32Array(cw * ch * 4) };
    for (var cy = 0; cy < ch; cy++) {
      for (var cx = 0; cx < cw; cx++) {
        var so = ((cy + minY) * img.w + (cx + minX)) * 4;
        var dof = (cy * cw + cx) * 4;
        cropped.d[dof] = img.d[so];
        cropped.d[dof + 1] = img.d[so + 1];
        cropped.d[dof + 2] = img.d[so + 2];
        cropped.d[dof + 3] = img.d[so + 3];
      }
    }
    if (fit === 'stretch') return resizeBox(cropped, tw, th);
    if (fit !== 'contain' && fit !== 'cover') throw new Error('未知贴合方式: ' + fit);

    var scale = fit === 'contain' ? Math.min(tw / cw, th / ch) : Math.max(tw / cw, th / ch);
    var nw = Math.max(1, Math.round(cw * scale));
    var nh = Math.max(1, Math.round(ch * scale));
    var small = resizeBox(cropped, nw, nh);

    var canvas = { w: tw, h: th, d: new Float32Array(tw * th * 4) };
    var ox = Math.floor((tw - nw) / 2), oy = Math.floor((th - nh) / 2);
    var sx0 = Math.max(0, -ox), sy0 = Math.max(0, -oy);
    var dx0 = Math.max(0, ox), dy0 = Math.max(0, oy);
    var cwCopy = Math.min(nw - sx0, tw - dx0), chCopy = Math.min(nh - sy0, th - dy0);
    for (var yy2 = 0; yy2 < chCopy; yy2++) {
      for (var xx2 = 0; xx2 < cwCopy; xx2++) {
        var s2 = ((yy2 + sy0) * nw + (xx2 + sx0)) * 4;
        var d2 = ((yy2 + dy0) * tw + (xx2 + dx0)) * 4;
        canvas.d[d2] = small.d[s2];
        canvas.d[d2 + 1] = small.d[s2 + 1];
        canvas.d[d2 + 2] = small.d[s2 + 2];
        canvas.d[d2 + 3] = small.d[s2 + 3];
      }
    }
    return canvas;
  }

  // 画布已是 tw×th，每格一个像素；按 alpha 加权取色
  function cellsFromCanvas(canvas) {
    var tw = canvas.w, th = canvas.h;
    var rgb = new Float32Array(tw * th * 3), a = new Float32Array(tw * th);
    for (var i = 0; i < tw * th; i++) {
      var o = i * 4;
      var alpha = canvas.d[o + 3] / 255;
      a[i] = alpha;
      if (alpha > 1e-3) {
        rgb[i * 3] = canvas.d[o];
        rgb[i * 3 + 1] = canvas.d[o + 1];
        rgb[i * 3 + 2] = canvas.d[o + 2];
      }
    }
    return { rgb: rgb, a: a, w: tw, h: th };
  }

  function dist2(l1, l2) {
    var d0 = l1[0] - l2[0], d1 = l1[1] - l2[1], d2 = l1[2] - l2[2];
    return d0 * d0 + d1 * d1 + d2 * d2;
  }

  function kmeans(labs, k) {
    if (labs.length <= k) return labs.slice();
    var centers = [labs[0].slice()];
    for (var c = 1; c < k; c++) {
      var best = -1, bestD = -1;
      for (var i = 0; i < labs.length; i++) {
        var md = Infinity;
        for (var j = 0; j < centers.length; j++) md = Math.min(md, dist2(labs[i], centers[j]));
        if (md > bestD) { bestD = md; best = i; }
      }
      centers.push(labs[best].slice());
    }
    for (var it = 0; it < 12; it++) {
      var sums = centers.map(function () { return [0, 0, 0, 0]; });
      for (var p = 0; p < labs.length; p++) {
        var bi = 0, bd = Infinity;
        for (var q = 0; q < centers.length; q++) {
          var dd = dist2(labs[p], centers[q]);
          if (dd < bd) { bd = dd; bi = q; }
        }
        var s = sums[bi];
        s[0] += labs[p][0]; s[1] += labs[p][1]; s[2] += labs[p][2]; s[3] += 1;
      }
      var moved = false;
      for (var m = 0; m < centers.length; m++) {
        var sm = sums[m];
        if (!sm[3]) continue;
        var next = [sm[0] / sm[3], sm[1] / sm[3], sm[2] / sm[3]];
        if (Math.sqrt(dist2(next, centers[m])) > 1e-3) moved = true;
        centers[m] = next;
      }
      if (!moved) break;
    }
    return centers;
  }

  function quantize(cells, brandName, maxColors, threshold) {
    var b = core.brand(brandName);
    var coords = [];
    for (var i = 0; i < cells.a.length; i++) if (cells.a[i] >= threshold) coords.push(i);
    if (!coords.length) throw new Error('没有一格的覆盖率 ≥ ' + threshold + '，请调低覆盖率阈值');

    var labs = coords.map(function (idx) {
      var x = idx % cells.w, y = (idx - x) / cells.w;
      var o = (y * cells.w + x) * 3;
      return core.rgbToLab([cells.rgb[o], cells.rgb[o + 1], cells.rgb[o + 2]]);
    });
    var centers = kmeans(labs, Math.max(2, maxColors));

    var picked = [];
    centers.forEach(function (center) {
      var hit = b.nearest(core.labToRgb(center), 1)[0][0];
      if (!picked.some(function (c) { return c.code === hit.code; })) picked.push(hit);
    });
    if (!picked.length) {
      var o0 = (coords[0] % cells.w) * 3;
      picked = [b.nearest([cells.rgb[o0], cells.rgb[o0 + 1], cells.rgb[o0 + 2]], 1)[0][0]];
    }

    var grid = [];
    for (var y = 0; y < cells.h; y++) {
      var row = [];
      for (var x = 0; x < cells.w; x++) row.push(null);
      grid.push(row);
    }
    for (var n = 0; n < coords.length; n++) {
      var idx2 = coords[n], x2 = idx2 % cells.w, y2 = (idx2 - x2) / cells.w;
      var bi2 = 0, bd2 = Infinity;
      for (var k2 = 0; k2 < picked.length; k2++) {
        var d2 = dist2(labs[n], picked[k2].lab);
        if (d2 < bd2) { bd2 = d2; bi2 = k2; }
      }
      grid[y2][x2] = picked[bi2].code;
    }
    return grid;
  }

  function cleanIsolated(grid, rounds) {
    if (rounds === undefined) rounds = 1;
    var h = grid.length, w = grid[0].length;
    for (var r = 0; r < rounds; r++) {
      var next = grid.map(function (row) { return row.slice(); });
      for (var y = 1; y < h - 1; y++) {
        for (var x = 1; x < w - 1; x++) {
          var code = grid[y][x];
          if (!code) continue;
          var neigh = [grid[y - 1][x], grid[y + 1][x], grid[y][x - 1], grid[y][x + 1]];
          if (neigh.every(function (n) { return n !== code; })) {
            var filled = neigh.filter(function (n) { return !!n; });
            if (filled.length) {
              var order = [], map = Object.create(null);
              filled.forEach(function (v) {
                if (!(v in map)) { map[v] = 0; order.push(v); }
                map[v] += 1;
              });
              order.sort(function (a, b) { return map[b] - map[a]; });
              next[y][x] = order[0];
            }
          }
        }
      }
      grid = next;
    }
    return grid;
  }

  function fromImage(imageData, opts) {
    opts = opts || {};
    var size = core.parseSize(opts.size || '50');
    var group = opts.group || 5;
    var aligned = core.alignSize(size, group);
    var tw = aligned[0], th = aligned[1];
    var brand = opts.brand || core.DEFAULT_BRAND;
    var colors = opts.colors || 10;
    var fit = opts.fit || 'contain';
    var bg = opts.bg || 'auto';
    var alphaThreshold = opts.alphaThreshold === undefined ? 0.5 : opts.alphaThreshold;
    var clean = opts.clean === undefined ? true : opts.clean;

    var img = toFloatImage(imageData);
    img = stripBackground(img, bg);
    var canvas = fitCanvas(img, tw, th, fit);
    var cells = cellsFromCanvas(canvas);
    var gridCells = quantize(cells, brand, colors, alphaThreshold);
    if (clean) gridCells = cleanIsolated(gridCells, 1);
    return new core.Grid(tw, th, gridCells, group, brand,
      { fit: fit, colors: colors });
  }

  return { fromImage: fromImage, cleanIsolated: cleanIsolated, kmeans: kmeans, resizeBox: resizeBox };
});
