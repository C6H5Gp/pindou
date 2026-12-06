# 拼豆图纸生成器（pindou）

把任意图片 / 已有像素图，生成**可直接照着摆豆**的拼豆图纸：网格按 **5×5 一组**打粗线，
每格标 MARD 豆号，附 COCO / 漫漫 / 盼盼 / 咪小窝 四家对照、用量统计和成品图。

```
pindou/
  palette.py   品牌色卡：加载、Lab 最近色、跨品牌对照、近色替代
  grid.py      网格模型（任意 W×H）：文本预设、图片转换、缩放、哈希
  render.py    图纸 / 成品图 / 预览 / CSV
  cli.py       命令行入口
  data/        5 个品牌色卡 JSON（离线可用）
presets/       定稿网格（可手改、可 diff）
tests/         标准库 unittest
out/           生成物（文件名带尺寸 + 内容哈希）
```

## 安装

```bash
pip install -r requirements.txt     # Pillow + numpy
```

本机已装好（Pillow 13 / numpy 2.5），直接跑即可。

## 常用命令

```bash
# 1) 用定稿网格出图纸（企鹅 50×50）
python3 -m pindou render presets/penguin_50.txt --out out/penguin --title 企鹅

# 2) 换尺寸：30×30（缩小时按面积众数，不产生新色）
python3 -m pindou render presets/penguin_50.txt --size 30 --out out/penguin --title 企鹅30

# 3) 图片直接转（新图入口）
python3 -m pindou from-image 照片.png --size 50 --colors 8 --fit contain

# 4) 已有像素 PNG 转成网格预设（用于导入定稿）
python3 -m pindou import-png 成品.png --output presets/xxx.txt

# 5) 查色号 / 跨品牌对照
python3 -m pindou palette --code H21 --cross
```

## 尺寸与网格规则

- `--size 50` 是 50×50，`--size 29x40` 是 宽×高。
- 尺寸默认向上吸附到「分组」的整数倍（默认 5）：`29 → 30`，加 `--no-align` 可关闭。
- 图纸：细线 1 格、粗线 5 格（`--group 10` 可改），外框 3px；顶部 `A B C…`、左侧 `1 2 3…` 是组号，
  方便口述“C3 那格”。
- 单元格过小（或豆号超过 4 字符）会自动切成**符号标注**（每色一个字母，色块里直接写字母），
  也可 `--label codes|symbols|none` 强制。
- `--board 29` 额外画 29×29 实体拼豆板分割线。

## 输出文件

一次生成 7 个文件，名字形如 `企鹅_50x50_336b6783_*`：

| 后缀 | 内容 |
|---|---|
| `_chart.png` | 图纸（分组网格 + 组号 + 色号 + 跨品牌对照表） |
| `_product.png` | 成品图 + 右侧色号条 |
| `_preview.png` | 800×800 放大预览（白底） |
| `_art.png` | 原尺寸像素图（透明底） |
| `_codes.csv` | 色号 / HEX / 四品牌对照 / 用量 |
| `.txt` | 网格预设（可直接改） |
| `.json` | 清单（尺寸、分组、用量、耗时无关的稳定哈希） |

文件名里的 `336b6783` 是**内容哈希**：内容不变名字不变，内容一改名字就变——避免看图的客户端缓存旧图。

## 预设格式

```
# size=50x50 group=5 codes=MARD
. . . H7 H7 H7 . . .
```

` . ` 表示不放豆，其余是豆号，空格分隔。手改后重跑 `render` 即可。

## 色号说明

- 色卡来自 [pindou-color-data](https://github.com/HansBug/pindou-color-data)（MARD 291 / COCO 291 /
  漫漫 278 / 盼盼 289 / 咪小窝 290）。
- 跨品牌用 Lab 色差就近匹配；差值 >12 标 `~`（近似，不保证同色），>20 直接标 `—`（不建议替代）。
- 透明豆 H1、T1 不参与自动选色与替代推荐。
- 已用实物瓶标签校准：`H21 = COCO A11 = 漫漫 G1 = 盼盼 291 = 咪小窝 276`；`H2 白` 可换 `H21 奶白`。
- 色卡是公开整理数据，**下单前请以实物色卡为准**。

## 网页模式（手机浏览器直接用）

```bash
python3 -m pindou.web --port 8765          # 默认只监听 127.0.0.1
```

打开 <http://127.0.0.1:8765/>：

- **选素材**：预设网格（自动出缩略图）或直接上传手机里的图
- **参数**：尺寸、颜色数、品牌、贴合方式、格子像素、分块（2×2 / 3×3 / 整版）
- **结果**：在线预览、色号表（含四品牌对照）、图纸/成品/CSV/TXT 下载、分块图

接口一览：`/api/health`、`/api/presets`、`/api/brands`、`/api/palette`、`POST /api/generate`、`/files/<job>/<file>`。
产物落在 `out/web/<job>/`，自动保留最近 40 个任务。

> 默认只绑 `127.0.0.1`（同一台手机上访问）。要在局域网其它设备打开，用 `--host 0.0.0.0`，并自行评估风险。

## 测试

```bash
python3 -m unittest discover -s tests -t .
```

覆盖：色号对照、网格文本往返、缩放计数守恒、渲染确定性（两次产物字节一致）、
50×50 成品与定稿**逐像素相同**。

## 已知限制

- 缩到很小的尺寸（如 29×29）时 1px 细节（眼镜框）会丢，这是物理限制；先看 `_preview.png` 确认再拼。
- `from-image` 是自动初稿，复杂图建议生成后 `import-png`/手改预设再出图。
- 暂不支持 A4 分页打印。
