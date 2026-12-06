# 拼豆图纸 · 安卓版

把 `pindou/` 的 Python 能力搬进一个离线 APK：选预设或传照片 → 出图纸/成品图/色号表，装到手机上就能用，不联网、不依赖电脑。

## 构建

前置（本机已具备）：

| 组件 | 位置/版本 |
|---|---|
| JDK | Temurin 21（`C:\Program Files\Eclipse Adoptium\jdk-21.0.11.10-hotspot`） |
| Android SDK | `C:\Users\limhg\Android\Sdk`（platform 35、build-tools 35.0.0） |
| Gradle | 系统 Gradle 9.7（`C:\Gradle\gradle-9.7.0`），AGP 8.9.1 |

```powershell
cd F:\拼豆图案生成\android
.\build-apk.ps1                     # 只构建，产物到 ..\dist\pindou-1.2.0-debug.apk
.\build-apk.ps1 -Install -Device 100.64.0.4:5555   # 构建 + 安装 + 启动
```

也可以直接用 Gradle：`gradle --no-daemon assembleDebug`。

两个本机专属的坑，配置里已经处理：

- 工程在中文路径 `F:\拼豆图案生成` 下，AGP 默认拒绝 → `android.overridePathCheck=true`；
- Gradle wrapper 下载 `services.gradle.org` 会超时 → 用系统 Gradle 9.7 直接构建（AGP 8.9.1 实测可用）。

## 结构

```
android/
├─ app/src/main/java/com/c6h5gp/pindou/
│  ├─ MainActivity.java   WebView 载入 assets/www/index.html、相册选图回调、返回键
│  └─ SaveBridge.java     Pindou.save(name, mime, dataUrl) 存到 Download/Pindou；Pindou.read(name) 读 assets
├─ app/src/main/assets/www/
│  ├─ index.html / app.js / style.css
│  └─ core/  sha256 · palette · grid · resize · fromimage · render（Python 模块的 JS 移植）
├─ app/src/main/res/mipmap-*/ic_launcher.png   图标（企鹅预设生成）
└─ tools/parity/  与 Python 版对拍的脚本
```

色卡和预设**不复制**：`app/build.gradle.kts` 里把 `../../pindou/pindou/data` 和 `../../pindou/presets` 加进 assets 源目录，APK 内落在 assets 根，改动 Python 工程的数据会同步进包。

## 能力对齐

| 能力 | Python 版 | APK |
|---|---|---|
| 预设网格（10 张） | ✅ | ✅ 缩略图列表 |
| 尺寸缩放（缩小面积众数 / 放大最近邻） | ✅ | ✅ |
| 图片转网格（去底/贴合/面积平均/Lab k-means/归品牌色/去孤立点） | ✅ | ✅ |
| 图纸（5×5 分组线、A/B 列号、1/2 行号、豆号或符号、对照表、脚注） | ✅ | ✅ 排版由 canvas 重画，非逐像素 |
| 成品图 / 800px 预览 / 透明底成品 | ✅ | ✅ |
| CSV（含四品牌对照，UTF-8 BOM） | ✅ | ✅ 与 Python 输出逐字节相同 |
| 网格 TXT / JSON | ✅ | ✅ TXT 与 Python 逐字节相同 |
| 分块导出（tile） | ✅ | ✅ |
| 拼豆板分格线 | ✅ | ✅ |

差异：图纸排版用 canvas 按同样规则重画（字体度量不同），像素级不等同；照片转网格在 k-means 初值上可能与 Python 有细微差别（本次实测企鹅预览图两者结果完全一致：838 颗 / 8 色 / digest `270a772f`）。

## 对拍

```powershell
node tools\parity\dump_grid.cjs F:\拼豆图案生成    # 网格摘要
python tools\parity\dump_grid.py                  # 同结构
node tools\parity\dump_art.cjs F:\拼豆图案生成     # 成品图 RGBA 哈希
python tools\parity\dump_art.py
```

2026-12-06 实测：10 张预设的尺寸/每色数量/digest **完全一致**；成品图 RGBA sha256 **完全一致**；真机保存的 CSV 与 TXT 与 Python 产物**逐字节相同**。

## 文件落点

保存的文件进手机 `Download/Pindou/`，命名沿用 Python 版：`<名称>_<宽>x<高>_<digest>_chart.png` 等。Android 10 以下退到应用私有 Downloads 目录（无需存储权限）。
