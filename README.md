# 拼豆图纸生成器（pindou）

2026-11-07 在手机端 DSH 容器里写的那份工程，2026-12-06 恢复到本机并跑通。
另有 `index.html` 是零依赖单页备选版（不需要 Python，手机上直接开）。

## 目录

```
F:\拼豆图案生成\
├─ pindou\            原版 Python 工程（主用）
│  ├─ pindou\         包：palette / grid / render / cli / web
│  ├─ presets\        6 张定稿网格（企鹅 50/80、猫 100、拱门 50、线稿 100）
│  ├─ tests\          30 个 unittest
│  ├─ tools\          head / redraw / shade / svg2png
│  ├─ data\           5 套品牌色卡（MARD 291 / COCO 291 / 漫漫 278 / 盼盼 289 / 咪小窝 290）
│  ├─ out\            生成物（按 尺寸+内容哈希 命名）
│  ├─ README.md       原版说明（网格规则、产物清单、色号口径）
│  └─ run_web.sh      网页启动脚本（Linux/macOS）
├─ index.html         零依赖单页版（图片→豆格、通用 48/24 色、PNG/CSV/JSON）
├─ android\           安卓 App（WebView + JS 移植，离线 APK，见 android\README.md）
├─ _test\             验证截图
└─ _original\         从手机拉回来的原始快照（tgz）
```

## 原版用法

依赖：Python 3.10+、Pillow、numpy（本机 3.13.9 / 12.3.0 / 2.5.1 已满足）。

```powershell
cd F:\拼豆图案生成\pindou

# 出图纸（企鹅 50×50，一次生成 7 个文件）
python -m pindou render presets/penguin_50.txt --out out/penguin --title 企鹅

# 换尺寸（缩小时按面积众数，不引入新色）
python -m pindou render presets/penguin_50.txt --size 29 --out out/penguin29 --title 企鹅29

# 图片直接转
python -m pindou from-image 照片.png --size 50 --colors 8 --fit contain

# 查色号 / 跨品牌对照
python -m pindou palette --code H21 --cross

# 网页模式（手机浏览器）
python -m pindou.web --host 0.0.0.0 --port 8765
```

网页入口：

| 位置 | 地址 |
|---|---|
| 本机 | http://127.0.0.1:8765/ |
| 局域网（手机） | http://192.168.1.59:8765/ |
| Tailscale（手机在外网） | http://100.64.0.2:8765/ |

接口：`/api/health`、`/api/presets`、`/api/brands`、`/api/palette?brand=`、`POST /api/generate`、`/files/<job>/<file>`。

## 安卓 App（2026-12-06）

`android\` 里是同一套算法的 JS 移植 + WebView 壳，打包成离线 APK：装到手机上直接出图纸，不用开电脑、不用连服务。

```powershell
cd F:\拼豆图案生成\android
.\build-apk.ps1 -Install -Device 100.64.0.4:5555
```

能力与 Python 版对齐（预设、尺寸缩放、图片转网格、图纸/成品/预览/CSV/TXT/JSON、分块导出），色卡与预设直接引用 `pindou\` 下的同一份文件。
与 Python 版的对拍结论：10 张预设的网格摘要与成品图像素哈希完全一致；真机保存的 CSV/TXT 与 Python 产物逐字节相同；图片转网格本次实测也完全一致（838 颗 / 8 色 / digest `270a772f`）。
差异：图纸排版由 canvas 重画，字体度量不同，非逐像素相同。

## 恢复与验证记录（2026-12-06）

- 来源：手机 `/data/data/dsh.android.client/files/linux/ubuntu/root/Documents/deepseek-harness/default-workspace/pindou`，
  经 `adb`（Tailscale `100.64.0.4:5555`，KernelSU root）打包拉回，快照在 `_original\pindou_all.tgz`。
- 单元测试：**30 个，29 通过**。唯一失败是 `test_art_matches_fixture`（PNG **字节**哈希）：
  生成物 826 B vs 基准 890 B，但解码后 **2500 个像素零差异** — 属 Pillow PNG 编码器版本差异，不是渲染回归。
  同一套里的确定性测试（两次产物字节一致）通过。
- CLI：`render presets/penguin_50.txt` 生成 7 个文件齐全（chart 119 KB / product / art / preview / codes / txt / json）。
- 网页：服务 v1.1.0 起在 `0.0.0.0:8765`；`POST /api/generate` 返回 200，50×50 共 1261 颗、15 色，耗时 0.18 s，
  五品牌对照齐全（例：H7 黑 = COCO B09 / 漫漫 F7 / 盼盼 14 / 咪小窝 14）。

## 已知限制

- 原版标注：缩到 29×29 时 1px 细节（眼镜框）会丢，先看 `_preview.png`；`from-image` 是自动初稿，复杂图建议改预设；不支持 A4 分页打印。
- 网页服务日志文件 `out\web-server.log` 里的中文是 GBK 乱码（启动进程未带 `PYTHONIOENCODING=utf-8`），不影响功能。
- `index.html` 是通用 48 色近似色，不对应任何品牌色号；要按 MARD/COCO 等真实色号下单，用 `pindou` 原版。
