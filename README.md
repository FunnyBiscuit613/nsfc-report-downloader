# 国自然结题报告下载器

把国家自然科学基金（NSFC）大数据知识管理服务门户里的**结题报告全文**整份抓下来，合成一个 PDF。

- 输入：项目详情页链接（`https://kd.nsfc.cn/finalDetails?id=xxxx`）或 32 位项目 ID
- 输出：`<项目名称>.pdf`；可选给 PDF 附上 OCR 可搜索文字层
- **中间图片自动清理**：PDF 合成并通过页数校验后，逐页原图会被删除，目录里只留成品 PDF
  （需要保留原图时，界面关掉「合成后删除图片」开关，或命令行加 `--keep-images`）
- 自动统计：全文共几页、成功下载几页、缺了哪几页、清理了多少图片释放多少空间

---

## ⚠️ 免责声明（请务必先读）

**本项目仅供个人学习与技术研究使用，严禁用于任何非法用途。**

1. **仅限学习交流**。本项目是一个 Python 网络请求、图形验证码识别、图像处理与
   PDF 合成的技术实践示例，目的是学习上述技术，不是提供一个内容获取工具。

2. **禁止商业使用**。不得将本项目或其产物用于任何商业用途、付费服务、
   二次分发或变现。

3. **禁止违法用途**。不得用于侵犯他人知识产权、非法获取或传播他人成果、
   批量爬取、恶意占用服务器资源、绕过访问控制实施攻击、或其他任何违反
   《中华人民共和国网络安全法》《数据安全法》《著作权法》及所在地法律法规的行为。

4. **尊重数据来源方的权利与条款**。报告全文的著作权归原作者及国家自然科学基金
   委员会所有。使用本项目前，你**必须自行确认**已获得合法授权，并遵守
   `kd.nsfc.cn` 的服务条款、`robots` 协议及合理使用约定。请勿高频、批量请求。

5. **使用风险自负**。本软件按"现状"提供，不附带任何明示或暗示的担保。
   因使用本软件产生的一切后果（包括但不限于账号被封、法律责任、数据丢失、
   服务端限制）由**使用者自行承担**，作者不承担任何责任。

6. **请勿传播获取的内容**。下载所得资料请仅限个人阅读研究，
   **不要上传到任何公开平台或分享给他人**。

**如果你不同意以上任何一条，请立即停止使用并删除本项目。**

---

## 环境

Python 3.9+，依赖 `Pillow`、`numpy`（滑块识别用），无需 requests、无需浏览器驱动。

```
pip install pillow numpy -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**图形界面依赖**（Fluent Design 风格）：

```
pip install PySide6 PySide6-Fluent-Widgets -i https://pypi.tuna.tsinghua.edu.cn/simple
```

> 注意包名是 **`PySide6-Fluent-Widgets`**，不是 `PyQt-Fluent-Widgets`。
> 后者是 PyQt5/PyQt6 分支，装到 PySide6 环境里时找不到 PyQt5，会在创建任意 Fluent 控件时
> 直接以 `0xC0000409` 崩溃退出（表现为程序一闪就没了）。

**可选：OCR 文字层**（让 PDF 可搜索/复制，见下文「OCR」一节）

```
pip install rapidocr-onnxruntime pymupdf -i https://pypi.tuna.tsinghua.edu.cn/simple
```

## 界面

用 **qfluentwidgets** 实现的 Fluent Design（Win11 观感）：云母材质窗口 + 原生圆角标题栏、左侧导航、圆角卡片、Fluent 开关与按钮。

- **下载页**：左栏「下载设置」卡（链接输入、目录选择、三个开关、进度条）+ 结果卡 + 使用说明；右栏运行日志
- **关于页**：版本与技术栈一览
- 底部状态条常驻显示当前状态（就绪 / 进行中 / 完成 / 失败）

## 使用

### 图形界面（推荐）

**直接双击 `启动.pyw`** 即可打开界面（无黑色控制台窗口，也不需要 bat 脚本）。
如果双击没反应，可在该目录下执行 `python 启动.pyw` 或 `python nsfc_downloader.py --gui`。

粘贴链接 → 选保存目录 → 点「开始下载」。

界面上的 **「生成可搜索 PDF（OCR）」** 开关默认打开；不需要文字层时**关掉即可**（不影响下载与合成）。若机器没装 OCR 引擎，该开关会自动置灰并提示安装命令。

日志里会看到逐页进度，结束后结果卡汇总页数与缺失页码。

### 命令行

```bash
python nsfc_downloader.py "https://kd.nsfc.cn/finalDetails?id=11478e9b3f996fe19acc53eca1696d4d" -o D:\报告
python nsfc_downloader.py 11478e9b3f996fe19acc53eca1696d4d --no-manual
python nsfc_downloader.py 11478e9b3f996fe19acc53eca1696d4d --ocr     # 额外生成可搜索 PDF
python nsfc_downloader.py 11478e9b3f996fe19acc53eca1696d4d --keep-images  # 保留中间图片
```

### 中间图片清理

下载过程中每页会先落成 PNG 原图，合成 PDF 后这些图片就没用了，程序默认会删掉。

**只在以下条件全部满足时才删：**

1. PDF 文件已生成且非空
2. PDF 页对象数量与实际下载页数**校验一致**（不一致说明合成有问题，保留图片便于排查）
3. 待删文件在本程序记录的页面清单里，且位于 PDF 所在目录、扩展名为 `.png/.jpg`

删除范围严格限制在 PDF 同目录：不碰子目录、不删 PDF 本身、不删其它扩展名文件。
清理后结果卡会多出一项「已清理图片」，日志里也会写出释放的空间。

| 场景 | 保留原图 | 合成后删除（默认） |
|---|---|---|
| 图形界面 | 关掉「合成后删除图片」开关 | 开关保持打开 |
| 命令行 | 加 `--keep-images` | 不加 |
| 代码调用 | `run(..., keep_images=True)` | `keep_images=False` |

## OCR（可选，默认开启，可手动关闭）

**目标**：整页识别文字，同时**版式与图片完全一致**。

做法不是"识别后重新排版"，而是**在原图页面上叠加一层不可见文字**（PDF `render_mode=3`）：

- 画面层：仍是原始扫描图，逐像素一致，不会被重排、错位或丢格式
- 文字层：按每个识别框的位置、字号写入不可见文本，因此 PDF 里**可选中、可搜索、可复制**
- 页码、页面尺寸、目录结构都与原 PDF 完全相同

引擎用 **RapidOCR**（Apache-2.0 开源，ONNX Runtime，纯 CPU，无需安装 Tesseract），中文识别准确率高。

开关方式：

| 场景 | 开启 | 关闭 |
|---|---|---|
| 图形界面 | 勾选「生成可搜索 PDF（OCR 文字层）」 | 取消勾选 |
| 命令行 | 加 `--ocr` | 不加（默认关闭） |
| 代码调用 | `run(..., ocr=True)` / `to_pdf(..., ocr=True)` | `ocr=False` |

已下载好的报告也可以单独补做文字层：

```python
import ocr, glob
ocr.add_text_layer(r'报告.pdf', sorted(glob.glob(r'报告/*.png')), log=print)
```

耗时参考：200dpi 的 A4 页约 10～13 秒/页，30 页约 5～6 分钟。OCR 失败不会影响成品，会保留纯图片 PDF 并给出提示。

## 实现要点

| 环节 | 说明 |
|---|---|
| 项目信息 | `POST /api/baseQuery/conclusionProjectInfo/{id}`，拿项目名、`hasReport` |
| 图形码 | AJ-Captcha 滑块：`/api/captcha/get` 取背景图+拼图块+`secretKey`+`token` |
| 滑块破解 | 背景图里挖了 1~3 个干扰缺口，用**归一化互相关（NCC）**逐像素匹配，对明暗缩放不敏感，挑出真正吻合的那块 |
| 加密 | 前端用 `AES/ECB/PKCS7 + secretKey` 加密 `{"x":拖动距离,"y":5}`，`token` 明文；本工具用纯 Python 实现的 AES 复刻（无第三方加密库）；**JSON 必须紧凑无空格**，否则服务端判定失败 |
| 取页凭证 | 校验通过后 `captchaVerification = AES(token + "---" + pointJson)`，作为 `tryCode` 取页；**站点已改为一次性**——同一 `tryCode` 只能取一页，第二次请求返回 460「验证码错误或已过期」，因此每页都需重新过一次图形码 |
| 逐页取图 | `POST /api/baseQuery/completeProjectReport`（id / index / tryCode）→ 返回该页 PNG 地址，直接下载 |
| 页数统计 | 逐页递增，某页返回空则判定末页；单页异常会向后探一页确认，最后统一补抓缺失页 |
| 合成 PDF | Pillow 多页保存，按 A4 宽 210mm 反推 DPI（约 200dpi），再用正则统计 PDF 内页对象数量做校验 |
| OCR 文字层（可选） | RapidOCR 识别每页 → PyMuPDF 在原页面按识别框位置写入 `render_mode=3` 不可见文字（坐标等比映射），画面与版式完全不动，仅增加可搜索文本 |

## 人工兜底

自动识别连续失败 5 次后，GUI 会弹出背景图，**在缺口位置点一下**即可（框选位置实时跟随鼠标）。命令行模式下会把验证码图片存到 `_captcha/puzzle.png` 并提示输入 x 坐标。

## 打包为 exe（Nuitka）

先装 Nuitka（首次打包会自动下载 MinGW64 编译器）：

```
pip install nuitka -i https://pypi.tuna.tsinghua.edu.cn/simple
```

**最省事**：双击 `build_nuitka.bat`，产物在 `build\` 下的 `.dist` 文件夹里。

### 体积怎么减下来的

旧版打包出来的 `.dist` 有 **250~400 MB**，主要浪费在这几处，新版逐一处理：

| 浪费来源 | 体积 | 处理方式 |
|---|---|---|
| **opencv（cv2.pyd + ffmpeg）** | ~126 MB | 本程序全流程用不到它（图片读入走 Pillow，OCR 引擎直接吃文件路径 / PIL 图）。`ocr.py` 里把图片用 PIL 转好后直接传给引擎，再用 `--nofollow-import-to=cv2` 彻底排除 |
| **pymupdf 参与 C 编译** | 编译期 40+ 分钟，且 **gcc 内存耗尽失败** | pymupdf 本体已是预编译的 `.pyd`，让 Nuitka 再编译会生成巨型 `.c`（`module.pymupdf.mupdf.c` 单文件编译 650 秒后 `cc1.exe: out of memory`）。改为只做数据拷贝 |
| **pymupdf/layout** | ~51 MB | 表格结构识别用，本项目不需要，`--nofollow-import-to=pymupdf.layout` |
| **pymupdf/mupdf-devel** | ~6.7 MB | 开发头文件，运行时无用 |
| **QtWebEngine / QtQuick / Qt3D / Multimedia** | ~250 MB+ | 只留 QtCore + QtGui + QtWidgets，其余 DLL 与 `PySide6\Qt*.pyd` 在 `scripts/prune_dist.bat` 里按清单删除 |
| **onnxruntime 的 transformers / quantization / tools / backend** | ~8 MB | 推理时用不到 |
| **MSVC 运行库** | ~1 MB ×N | `--include-windows-runtime-dlls=no` |

### 关于「能否只加载用到的函数，不加载整个库」

能，而且这正是上面瘦身的关键手段。具体做了三件事：

**1. 把重量级导入收进函数内部**（`ocr.py`）

不在文件顶层 `import` 任何重依赖，只在真正用到它的那一个函数里导入：

```python
def _pdf_lib():
    try:
        import pymupdf      # 只有要读写 PDF 时才导入
        return pymupdf
    except Exception:
        import fitz
        return fitz

def _get_engine(log=None):
    global _engine
    if _engine is None:
        from rapidocr_onnxruntime import RapidOCR   # 首次识别才初始化
        _engine = RapidOCR()
    return _engine
```

这样带来的直接收益：**Nuitka 是按 import 链收集模块的**，顶层 `import rapidocr_onnxruntime` 会把它的整条依赖链（包括它自己的 `import cv2`）一起拖进产物；改成函数内导入后，那条链不会被展开。

**2. 绕开 OCR 内部的 cv2 解码路径**

RapidOCR 的 `LoadImage` 内部用 cv2 读图，但它也接受 numpy 数组 / PIL 图。所以先让 Pillow 解码，再把 PIL 对象直接交给引擎，检查流程里**一次都不触碰 cv2**：

```python
with Image.open(img_path) as im:
    items = ocr_page(im.convert('RGB'), log)   # 传 PIL 对象，不走 cv2
```

**3. 只保留真正被引用的 Qt 模块**

`--include-qt-plugins` 只带 `platforms,styles,imageformats,iconengines`，再用 `--nofollow-import-to=PyQt5,PyQt6,tkinter` 和清理脚本把其余 Qt DLL / pyd 删净。

### 完整命令

```bat
python -m nuitka app_pyside.py ^
  --standalone ^
  --enable-plugins=pyside6 ^
  --include-qt-plugins=platforms,styles,imageformats,iconengines ^
  --windows-console-mode=disable ^
  --windows-icon-from-ico=assets/nsfc.ico ^
  --include-data-dir=assets=assets ^
  --include-package=ui ^
  --include-module=ocr ^
  --include-package=qfluentwidgets ^
  --include-package-data=qfluentwidgets ^
  --include-module=crypto_aes ^
  --include-module=nsfc_core ^
  --include-package=rapidocr_onnxruntime ^
  --include-package-data=rapidocr_onnxruntime ^
  --include-package=pymupdf ^
  --include-package-data=pymupdf ^
  --nofollow-import-to=pymupdf.layout ^
  --nofollow-import-to=pymupdf.mupdf-devel ^
  --nofollow-import-to=cv2 ^
  --nofollow-import-to=PyQt5 ^
  --nofollow-import-to=PyQt6 ^
  --nofollow-import-to=tkinter ^
  --include-windows-runtime-dlls=no ^
  --file-version=1.4.0 ^
  --product-version=1.4.0 ^
  --assume-yes-for-downloads ^
  --mingw64 ^
  --output-dir=build ^
  --output-filename=NSFC-Report-Downloader.exe
```

关键参数说明：

| 参数 | 作用 |
|---|---|
| `--enable-plugins=pyside6` | 自动收集 Qt 运行时；配合 `--include-qt-plugins` 带上平台/样式/图片格式插件 |
| `--include-package=qfluentwidgets` | Fluent 控件库。它的图标/样式资源全部内嵌在 `_rc/resource.py`，**不需要额外的数据目录** |
| `--include-package-data=rapidocr_onnxruntime` | **必加**，否则 OCR 模型（约 15 MB）不会被打包 |
| `--nofollow-import-to=pymupdf.layout` | 跳过 51 MB 的版面分析子包 |
| `--nofollow-import-to=cv2` | 彻底不收集 opencv |
| `--include-windows-runtime-dlls=no` | 不带 MSVC 运行库副本 |
| `--windows-console-mode=disable` | 不弹黑色控制台；调试时改成 `force` 看报错 |

打包后还会自动调用 `scripts/prune_dist.bat` 做最后瘦身（按清单删 Qt 大件、pymupdf 冗余、onnxruntime 训练代码），并打印缩减前后的体积。

### 验证产物是否真的完整

编译通过不代表依赖齐全，**务必跑一次自检**：

```bat
build\app_pyside.dist\NSFC-Report-Downloader.exe --selftest
```

会逐项检查并写入 exe 同目录的 `selftest.txt`：Python 依赖 → cv2 内核可用且已剔除 ffmpeg → UI 模块 → 图标 → Fluent 控件实例化 → OCR 引擎 → OCR 模型文件 → **OCR 实际识别一张图** → PDF 读写 → 图片清理。全部 `[OK]` 才算通过。

其它说明：

- **单文件版**：再加 `--onefile --onefile-tempdir-spec="{CACHE_DIR}/NSFC/{VERSION}"`。启动时解压到缓存，首次会慢几秒。
- **分发**：`--standalone` 的产物是整个 `.dist` 文件夹，必须整体拷贝，不能只拿 exe。
- **改图标**：直接替换 `assets/nsfc.ico`，或改 `assets/make_icon.py` 后重新生成（`python assets/make_icon.py`）。

## 制作安装包（Inno Setup）

先装 [Inno Setup 6 或 7](https://jrsoftware.org/isdl.php)，然后双击 **`scripts\build_installer.bat`**（需先跑过 `build_nuitka.bat`）。

产物：`output\NSFC-Report-Downloader-Setup-1.4.0.exe`

| 项 | 大小 |
|---|---|
| `build\app_pyside.dist`（运行目录） | 340 MB |
| 安装包 | **87 MB**（压到 25.6%） |
| 安装后占用 | 340 MB |

体积是怎么压下来的：

| 手段 | 效果 |
|---|---|
| `Compression=lzma2/ultra64` | Inno 支持的最高压缩档，DLL/PYD 实测能压到 20~35% |
| `SolidCompression=yes` | 所有文件压成一个流，小文件收益明显 |
| `Excludes` 排除 `.pdb`/`__pycache__` | 调试符号与字节码缓存不进包 |
| 安装包只装一次 Qt 运行库 | 无重复副本 |

**踩过的坑：不要在 `Excludes` 里写 `*.py`。** 我最初为了省体积排除了所有 `.py`，结果安装后 PDF 功能直接失效——pymupdf 的核心逻辑虽然在 `.pyd` 里，但它的 `__init__.py`/`mupdf.py` 是运行时必需的导入入口，排掉就 `module 'pymupdf' has no attribute 'open'`。这类问题只有实际安装后跑 `--selftest` 才会暴露。

安装包特性：

- 默认装到 `{autopf}\NSFC Report Downloader`，**不需要管理员权限**（`PrivilegesRequired=lowest`）
- 中英双语安装向导，欢迎页直接提示「仅供学习研究」的免责说明
- 创建开始菜单快捷方式，桌面图标可选（默认不勾）
- 自带卸载程序，注册到「应用和功能」

## 项目主页

`docs/index.html` 是一个静态落地页，可直接用 GitHub Pages 托管：

```
docs/
├── index.html   单文件页面（内置 CSS，无外部依赖）
└── icon.png     图标
```

启用方式：仓库 **Settings → Pages → Source** 选 `Deploy from a branch`，分支选 `main`，目录选 `/docs`，保存后访问 `https://<用户名>.github.io/nsfc-report-downloader/`。

页面包含：功能卡片、工作原理四步、使用方式与命令示例、打包体积对比、完整免责声明。跟随系统深色模式，移动端自适应。

## 注意

- 站点目前是**一次性验证码**：每取一页都要过一次图形码（自动识别约 1 秒/次），页数多时整体会慢一些；验证码失败会自动换新码重试。图片地址带 `?e=…&s=…` 签名，直接下载即可。
- 站点每页图片约 200KB～1.2MB，受对方带宽限制，一份 30 多页的报告大约 5～8 分钟。
- 仅用于个人科研资料留存，请遵守网站使用条款，不要高频批量抓取。
