; ===========================================================================
;  NSFC 结题报告下载器 —— Inno Setup 安装包脚本
;
;  用法：
;    "C:\Program Files\Inno Setup 7\ISCC.exe" installer.iss
;  或双击 scripts\build_installer.bat
;
;  体积优化要点：
;    1. Compression=lzma2/ultra64 —— Inno 支持的最高压缩档，DLL/PYD 能压到 20~35%
;    2. SolidCompression=yes —— 所有文件压成一个流，小文件收益明显
;    3. 不打包 .pdb / __pycache__ / 源码（Excludes）
;    4. 不生成 unins000.dat 之外的冗余（Uninstallable=yes 用最小卸载器）
; ===========================================================================

#define AppName        "NSFC 结题报告下载器"
#define AppNameEn      "NSFC Report Downloader"
#define AppVersion     "1.4.0"
#define AppPublisher   "FunnyBiscuit613"
#define AppURL         "https://github.com/FunnyBiscuit613/nsfc-report-downloader"
#define AppExeName     "NSFC-Report-Downloader.exe"

; 打包源目录（Nuitka standalone 产物）
#define SourceDir      "build\app_pyside.dist"

[Setup]
AppId={{8F3C2A1E-7B4D-4E9A-A6C5-1D2E3F4A5B6C}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}

; 默认安装到用户级目录，避免 UAC 提示（不需要管理员权限）
DefaultDirName={autopf}\NSFC Report Downloader
DefaultGroupName={#AppName}
AllowNoIcons=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; 版本信息
VersionInfoVersion={#AppVersion}
VersionInfoCompany={#AppPublisher}
VersionInfoDescription={#AppName} 安装程序
VersionInfoProductName={#AppNameEn}
VersionInfoProductVersion={#AppVersion}
VersionInfoCopyright=For personal research use only

OutputDir=output
OutputBaseFilename=NSFC-Report-Downloader-Setup-{#AppVersion}
SetupIconFile=assets\nsfc.ico
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}

; ---------- 体积优化核心 ----------
Compression=lzma2/ultra64
SolidCompression=yes
LZMADictionarySize=1048576
InternalCompressLevel=max

WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinese"; MessagesFile: "compiler:Default.isl,compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; \
    GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; 整个 standalone 目录打包。
; 注意：不能排除 *.py —— pymupdf 是纯 .py 包装（核心逻辑在 .pyd 里），
; 它的 __init__.py / mupdf.py 是运行时必需的，排掉了 PDF 功能会直接失效。
; 只排除调试符号、字节码缓存和运行期日志。
Source: "{#SourceDir}\*"; DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs; \
    Excludes: "*.pdb,__pycache__\*,selftest.txt,*.log,*.pyc"

[Icons]
; 开始菜单
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; \
    IconFilename: "{app}\assets\nsfc.ico"
Name: "{group}\{cm:UninstallProgram,{#AppName}}"; Filename: "{uninstallexe}"
; 桌面（可选）
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; \
    IconFilename: "{app}\assets\nsfc.ico"; Tasks: desktopicon

[Run]
; 安装完成后可选启动
Filename: "{app}\{#AppExeName}"; \
    Description: "{cm:LaunchProgram,{#AppName}}"; \
    Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 清理运行期产生的缓存目录
Type: filesandordirs; Name: "{app}\__pycache__"

[Messages]
chinese.WelcomeLabel2=即将在您的电脑上安装 [name/ver]。%n%n本软件仅供个人学习与技术研究使用，严禁用于任何非法用途。请遵守数据来源网站的服务条款，尊重报告作者的著作权。
chinese.FinishedLabel=安装完成。%n%n使用前请阅读程序内的免责声明：本工具仅供个人学习研究，下载所得资料请勿公开传播或用于商业用途。
