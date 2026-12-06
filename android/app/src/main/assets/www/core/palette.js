/* 品牌色卡：加载、Lab 最近色、跨品牌对照（与 pindou/palette.py 对齐） */
(function (global, factory) {
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  global.PindouCore = Object.assign(global.PindouCore || {}, api);
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var BRAND_FILES = {
    'MARD': 'mard-291.json',
    'COCO': 'coco-291.json',
    '漫漫': 'manman-278.json',
    '盼盼': 'panpan-289.json',
    '咪小窝': 'mixiaowo-290.json'
  };
  var BRANDS = Object.keys(BRAND_FILES);
  var DEFAULT_BRAND = 'MARD';
  var SOLID_GROUPS = 'ABCDEFGHM';
  var EXCLUDE = { H1: 1, T1: 1 };
  var PREFERRED_ALTS = { H2: 'H21' };
  var ALIASES = { H21: { COCO: 'A11', 漫漫: 'G1', 盼盼: '291', 咪小窝: '276' } };

  var DATA = {};       // brand -> 原始 json
  var CACHE = {};      // brand -> Brand 实例

  function hexToRgb(value) {
    var v = String(value).trim().replace(/^#/, '');
    if (v.length !== 6) throw new Error('非法颜色值: ' + value);
    return [parseInt(v.slice(0, 2), 16), parseInt(v.slice(2, 4), 16), parseInt(v.slice(4, 6), 16)];
  }

  function rgbToHex(rgb) {
    return '#' + rgb.map(function (c) {
      var n = Math.round(c);
      return (n < 16 ? '0' : '') + n.toString(16).toUpperCase();
    }).join('');
  }

  function rgbToLab(rgb) {
    var lin = rgb.map(function (c) {
      var v = c / 255;
      return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    });
    var m = [[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]];
    var xyz = [0, 1, 2].map(function (i) {
      return lin[0] * m[i][0] + lin[1] * m[i][1] + lin[2] * m[i][2];
    });
    xyz = [xyz[0] / 0.95047, xyz[1] / 1.0, xyz[2] / 1.08883];
    var f = xyz.map(function (t) { return t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116; });
    return [116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])];
  }

  function labToRgb(lab) {
    var L = lab[0], a = lab[1], b = lab[2];
    var fy = (L + 16) / 116, fx = fy + a / 500, fz = fy - b / 200;
    function finv(t) { var t3 = t * t * t; return t3 > 0.008856 ? t3 : (t - 16 / 116) / 7.787; }
    var xyz = [finv(fx) * 0.95047, finv(fy) * 1.0, finv(fz) * 1.08883];
    var m = [[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]];
    var rgb = [0, 1, 2].map(function (i) {
      return xyz[0] * m[i][0] + xyz[1] * m[i][1] + xyz[2] * m[i][2];
    });
    return rgb.map(function (v) {
      var c = v <= 0.0031308 ? v * 12.92 : 1.055 * Math.pow(Math.max(v, 0), 1 / 2.4) - 0.055;
      return Math.round(Math.min(1, Math.max(0, c)) * 255);
    });
  }

  function deltaE2(labA, labB) {
    var dl = labA[0] - labB[0], da = labA[1] - labB[1], db = labA[2] - labB[2];
    return dl * dl + da * da + db * db;
  }

  function setData(name, raw) {
    DATA[name] = raw;
    delete CACHE[name];
  }

  function Brand(name) {
    var raw = DATA[name];
    if (!raw) throw new Error('色卡未加载: ' + name);
    this.name = name;
    this.colors = (raw.colors || []).map(function (c) {
      var rgb = c.rgb && c.rgb.length === 3 ? c.rgb.slice() : hexToRgb(c.hex);
      return { code: c.code, hex: String(c.hex).toUpperCase(), rgb: rgb, lab: rgbToLab(rgb), group: c.group || '' };
    });
    this._byCode = {};
    for (var i = 0; i < this.colors.length; i++) this._byCode[this.colors[i].code] = this.colors[i];
    this.solid = this.colors.filter(function (c) { return SOLID_GROUPS.indexOf(c.group) >= 0; });
    if (!this.solid.length) this.solid = this.colors;
  }

  Brand.prototype.get = function (code) {
    var c = this._byCode[code];
    if (!c) throw new Error(this.name + ' 没有色号 ' + code);
    return c;
  };

  Brand.prototype.has = function (code) { return !!this._byCode[code]; };

  // limit=1 时与 Python nearest() 同义：按 ΔE² 升序，跳过透明豆 H1/T1
  Brand.prototype.nearest = function (rgb, limit, solidOnly) {
    if (limit === undefined) limit = 1;
    if (solidOnly === undefined) solidOnly = true;
    var lab = rgbToLab(rgb);
    var pool = solidOnly ? this.solid : this.colors;
    var scored = pool.map(function (c, i) { return { c: c, d: deltaE2(lab, c.lab), i: i }; });
    scored.sort(function (a, b) { return a.d - b.d || a.i - b.i; });
    var out = [];
    for (var i = 0; i < scored.length && out.length < Math.max(1, limit); i++) {
      if (EXCLUDE[scored[i].c.code]) continue;
      out.push([scored[i].c, Math.sqrt(scored[i].d)]);
    }
    return out;
  };

  Brand.prototype.alternatives = function (code, maxDelta) {
    if (maxDelta === undefined) maxDelta = 8;
    var base = this.get(code);
    var preferred = PREFERRED_ALTS[code];
    var result = [];
    if (preferred && this.has(preferred)) result.push([this.get(preferred), 0]);
    var near = this.nearest(base.rgb, 6);
    for (var i = 0; i < near.length; i++) {
      var c = near[i][0], d = near[i][1];
      if (c.code === code || d > maxDelta) continue;
      if (result.some(function (r) { return r[0].code === c.code; })) continue;
      result.push([c, d]);
    }
    return result;
  };

  function brand(name) {
    name = name || DEFAULT_BRAND;
    if (!CACHE[name]) CACHE[name] = new Brand(name);
    return CACHE[name];
  }

  function round1(v) { return Math.round(v * 10) / 10; }

  function crossRef(code, base) {
    base = base || DEFAULT_BRAND;
    if (ALIASES[code] && base === DEFAULT_BRAND) {
      var alias = {};
      Object.keys(ALIASES[code]).forEach(function (b) {
        if (b !== base) alias[b] = { code: ALIASES[code][b], delta: 0, approx: false };
      });
      return alias;
    }
    var color = brand(base).get(code);
    var result = {};
    BRANDS.forEach(function (name) {
      if (name === base) return;
      var hit = brand(name).nearest(color.rgb, 1)[0];
      var delta = hit[1];
      if (delta > 20) result[name] = { code: '—', delta: round1(delta), approx: true };
      else result[name] = { code: hit[0].code, delta: round1(delta), approx: delta > 12 };
    });
    return result;
  }

  // Android WebView 里 file:// 页面不能 fetch，优先走 Pindou.read 桥；桌面调试回退 fetch
  function readText(name) {
    if (typeof window !== 'undefined' && window.Pindou && window.Pindou.read) {
      var s = window.Pindou.read(name);
      if (s !== null && s !== undefined) return Promise.resolve(s);
    }
    return fetch(name).then(function (r) {
      if (!r.ok) throw new Error('加载失败: ' + name);
      return r.text();
    });
  }

  // 浏览器里从 assets 根加载全部色卡；Node 侧直接用 setData 注入
  function loadAll(baseUrl) {
    baseUrl = baseUrl || '';
    return Promise.all(BRANDS.map(function (name) {
      return readText(baseUrl + BRAND_FILES[name]).then(function (text) {
        setData(name, JSON.parse(text));
      });
    }));
  }

  return {
    BRANDS: BRANDS,
    BRAND_FILES: BRAND_FILES,
    DEFAULT_BRAND: DEFAULT_BRAND,
    EXCLUDE: EXCLUDE,
    hexToRgb: hexToRgb,
    rgbToHex: rgbToHex,
    rgbToLab: rgbToLab,
    labToRgb: labToRgb,
    setData: setData,
    brand: brand,
    crossRef: crossRef,
    readText: readText,
    loadAll: loadAll
  };
});
