#!/usr/bin/env node
/* 用 JS 核心解析全部预设，输出与 dump_grid.py 同结构的 JSON。
   用法：node dump_grid.cjs [仓库根目录] */
'use strict';

const fs = require('fs');
const path = require('path');

const root = process.argv[2] || path.resolve(__dirname, '../../..');
const coreDir = path.join(root, 'android/app/src/main/assets/www/core');

require(path.join(coreDir, 'palette.js'));
require(path.join(coreDir, 'sha256.js'));
const { Grid } = require(path.join(coreDir, 'grid.js'));
const palette = require(path.join(coreDir, 'palette.js'));

const dataDir = path.join(root, 'pindou/pindou/data');
const presetDir = path.join(root, 'pindou/presets');

for (const name of palette.BRANDS) {
  const file = path.join(dataDir, palette.BRAND_FILES[name]);
  palette.setData(name, JSON.parse(fs.readFileSync(file, 'utf8')));
}

const out = [];
for (const name of fs.readdirSync(presetDir).filter((f) => f.endsWith('.txt')).sort()) {
  const grid = Grid.fromText(fs.readFileSync(path.join(presetDir, name), 'utf8'));
  out.push({
    file: name,
    w: grid.width,
    h: grid.height,
    group: grid.group,
    brand: grid.brand,
    total: grid.total(),
    digest: grid.digest(),
    counts: grid.counts()
  });
}

process.stdout.write(JSON.stringify(out, null, 2) + '\n');
