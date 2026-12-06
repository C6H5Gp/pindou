/* 网格模型：解析预设、计数、内容哈希、回写文本（与 pindou/grid.py 对齐） */
(function (global, factory) {
  var api = factory(global.PindouCore || {});
  if (typeof module === 'object' && module.exports) module.exports = api;
  global.PindouCore = Object.assign(global.PindouCore || {}, api);
})(typeof globalThis !== 'undefined' ? globalThis : this, function (core) {
  'use strict';

  var HEADER_RE = /^#\s*size=(\d+)x(\d+)\s+group=(\d+)\s+codes=(\S+)\s*$/;

  function parseSize(spec) {
    var w, h;
    if (Array.isArray(spec)) {
      if (spec.length !== 2) throw new Error('尺寸需要 (宽, 高)');
      w = parseInt(spec[0], 10);
      h = parseInt(spec[1], 10);
    } else {
      var text = String(spec).trim().toLowerCase().replace(/\*/g, 'x');
      if (text.indexOf('x') >= 0) {
        var parts = text.split('x');
        w = parseInt(parts[0], 10);
        h = parseInt(parts[1], 10);
      } else {
        w = h = parseInt(text, 10);
      }
    }
    if (!(w > 0) || !(h > 0)) throw new Error('尺寸必须为正: ' + spec);
    return [w, h];
  }

  function alignSize(size, group) {
    function up(v) { return Math.max(group, Math.ceil(v / group) * group); }
    return [up(size[0]), up(size[1])];
  }

  function Grid(width, height, cells, group, brand, meta) {
    this.width = width;
    this.height = height;
    this.cells = cells;
    this.group = group === undefined || group === null ? 5 : group;
    this.brand = brand || 'MARD';
    this.meta = meta || {};
    if (cells.length !== height) throw new Error('行数 ' + cells.length + ' 与高度 ' + height + ' 不符');
    for (var y = 0; y < cells.length; y++) {
      if (cells[y].length !== width) {
        throw new Error('第 ' + (y + 1) + ' 行有 ' + cells[y].length + ' 列，应为 ' + width);
      }
    }
  }

  Grid.prototype.get = function (x, y) {
    if (x >= 0 && x < this.width && y >= 0 && y < this.height) return this.cells[y][x];
    return null;
  };

  // 与 Counter.most_common() 同序：数量降序，同数量保持首次出现顺序
  Grid.prototype.counts = function () {
    var order = [];
    var map = Object.create(null);
    for (var y = 0; y < this.height; y++) {
      for (var x = 0; x < this.width; x++) {
        var code = this.cells[y][x];
        if (!code) continue;
        if (!(code in map)) { map[code] = 0; order.push(code); }
        map[code] += 1;
      }
    }
    order.sort(function (a, b) { return map[b] - map[a]; });
    var out = {};
    order.forEach(function (code) { out[code] = map[code]; });
    return out;
  };

  Grid.prototype.total = function () {
    var c = this.counts(), n = 0;
    Object.keys(c).forEach(function (k) { n += c[k]; });
    return n;
  };

  Grid.prototype.allCodes = function () { return Object.keys(this.counts()); };

  Grid.prototype.hexOf = function (code) {
    return core.brand(this.brand).get(code).hex;
  };

  Grid.prototype.digest = function () {
    var rows = this.cells.map(function (row) {
      return row.map(function (code) { return code || '.'; }).join(' ');
    });
    var payload = this.width + 'x' + this.height + '|' + this.brand + '|' + rows.join('\n');
    return core.sha256Text(payload).slice(0, 8);
  };

  Grid.prototype.toText = function () {
    var lines = ['# size=' + this.width + 'x' + this.height + ' group=' + this.group + ' codes=' + this.brand];
    for (var y = 0; y < this.height; y++) {
      lines.push(this.cells[y].map(function (code) { return code || '.'; }).join(' '));
    }
    return lines.join('\n') + '\n';
  };

  Grid.prototype.copy = function () {
    return new Grid(this.width, this.height, this.cells.map(function (r) { return r.slice(); }),
      this.group, this.brand, Object.assign({}, this.meta));
  };

  Grid.fromText = function (text) {
    var header = null;
    var rows = [];
    var lines = String(text).split(/\r?\n/);
    for (var i = 0; i < lines.length; i++) {
      var line = lines[i].trim();
      if (!line) continue;
      if (line.charAt(0) === '#') {
        var m = HEADER_RE.exec(line);
        if (m) header = [parseInt(m[1], 10), parseInt(m[2], 10), parseInt(m[3], 10), m[4]];
        continue;
      }
      rows.push(line.split(/\s+/).map(function (t) {
        return (t === '.' || t === '-' || t === '_') ? null : t;
      }));
    }
    if (!rows.length) throw new Error('没有读到网格行');
    var w, h, group, brand;
    if (header) {
      w = header[0]; h = header[1]; group = header[2]; brand = header[3];
      if (w !== rows[0].length || h !== rows.length) {
        throw new Error('头部声明 ' + w + 'x' + h + '，实际 ' + rows[0].length + 'x' + rows.length);
      }
    } else {
      w = rows[0].length; h = rows.length; group = 5; brand = core.DEFAULT_BRAND || 'MARD';
    }
    for (var r = 0; r < rows.length; r++) {
      if (rows[r].length !== w) throw new Error('第 ' + (r + 1) + ' 行有 ' + rows[r].length + ' 列，应为 ' + w);
    }
    return new Grid(w, h, rows, group, brand);
  };

  return { Grid: Grid, parseSize: parseSize, alignSize: alignSize };
});
