#!/usr/bin/env node
/* 用 JS 核心生成成品图 RGBA，输出每张预设的 sha256，供与 Python 版对比。 */
'use strict';

const fs = require('fs');
const path = require('path');
const crypto = require('crypto');

const root = process.argv[2] || path.resolve(__dirname, '../../..');
const coreDir = path.join(root, 'android/app/src/main/assets/www/core');

const palette = require(path.join(coreDir, 'palette.js'));
const { sha256Bytes } = require(path.join(coreDir, 'sha256.js'));
const { Grid } = require(path.join(coreDir, 'grid.js'));

const dataDir = path.join(root, 'pindou/pindou/data');
const presetDir = path.join(root, 'pindou/presets');

for (const name of palette.BRANDS) {
  palette.setData(name, JSON.parse(fs.readFileSync(path.join(dataDir, palette.BRAND_FILES[name]), 'utf8')));
}

const out = [];
for (const name of fs.readdirSync(presetDir).filter((f) => f.endsWith('.txt')).sort()) {
  const grid = Grid.fromText(fs.readFileSync(path.join(presetDir, name), 'utf8'));
  const brand = palette.brand(grid.brand);
  const buf = Buffer.alloc(grid.width * grid.height * 4);
  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const code = grid.cells[y][x];
      if (!code || code === 'H1') continue;   // python: render_art 跳过空格与 H1
      const rgb = brand.get(code).rgb;
      const o = (y * grid.width + x) * 4;
      buf[o] = rgb[0]; buf[o + 1] = rgb[1]; buf[o + 2] = rgb[2]; buf[o + 3] = 255;
    }
  }
  out.push({
    file: name,
    w: grid.width,
    h: grid.height,
    rgba_sha256: sha256Bytes(new Uint8Array(buf))
  });
}

process.stdout.write(JSON.stringify(out, null, 2) + '\n');
