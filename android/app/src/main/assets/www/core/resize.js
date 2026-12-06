/* 网格缩放：缩小按面积众数、放大按最近邻（与 grid.py 的 _resize_area/_resize_nearest 对齐） */
(function (global, factory) {
  var api = factory(global.PindouCore || {});
  if (typeof module === 'object' && module.exports) module.exports = api;
  global.PindouCore = Object.assign(global.PindouCore || {}, api);
})(typeof globalThis !== 'undefined' ? globalThis : this, function (core) {
  'use strict';

  var Grid = core.Grid;

  function mostCommon(list) {
    var order = [], map = Object.create(null);
    for (var i = 0; i < list.length; i++) {
      var v = list[i];
      if (!(v in map)) { map[v] = 0; order.push(v); }
      map[v] += 1;
    }
    order.sort(function (a, b) { return map[b] - map[a]; });
    return order[0];
  }

  function resizeNearest(grid, tw, th) {
    var out = [];
    for (var y = 0; y < th; y++) {
      var sy = Math.min(grid.height - 1, Math.floor(y * grid.height / th));
      var row = [];
      for (var x = 0; x < tw; x++) {
        var sx = Math.min(grid.width - 1, Math.floor(x * grid.width / tw));
        row.push(grid.cells[sy][sx]);
      }
      out.push(row);
    }
    return out;
  }

  function resizeArea(grid, tw, th) {
    var out = [];
    for (var y = 0; y < th; y++) {
      var y0 = Math.floor(y * grid.height / th);
      var y1 = Math.max(y0 + 1, Math.floor((y + 1) * grid.height / th));
      var row = [];
      for (var x = 0; x < tw; x++) {
        var x0 = Math.floor(x * grid.width / tw);
        var x1 = Math.max(x0 + 1, Math.floor((x + 1) * grid.width / tw));
        var block = [];
        for (var yy = y0; yy < Math.min(y1, grid.height); yy++) {
          for (var xx = x0; xx < Math.min(x1, grid.width); xx++) {
            var c = grid.cells[yy][xx];
            if (c) block.push(c);
          }
        }
        row.push(block.length ? mostCommon(block) : null);
      }
      out.push(row);
    }
    return out;
  }

  Grid.prototype.resized = function (size, mode, align) {
    if (mode === undefined) mode = 'auto';
    if (align === undefined) align = true;
    var twth = core.parseSize(size);
    var tw = twth[0], th = twth[1];
    if (align) { twth = core.alignSize([tw, th], this.group); tw = twth[0]; th = twth[1]; }
    if (tw === this.width && th === this.height) return this.copy();
    var down = tw * th < this.width * this.height;
    var useArea = mode === 'area' || (mode === 'auto' && down);
    var cells = useArea ? resizeArea(this, tw, th) : resizeNearest(this, tw, th);
    return new Grid(tw, th, cells, this.group, this.brand);
  };

  return { resizeNearest: resizeNearest, resizeArea: resizeArea };
});
