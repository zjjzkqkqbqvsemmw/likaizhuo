; 知识库 · Inno Setup 打包脚本
; 用 ISCC.exe 编译：ISCC.exe kb_setup.iss

#define AppName "知识库"
#define AppVersion "1.0.0"
#define AppPublisher "知识库"
#define AppExeName "知识库.exe"
#define SourceDir "发行版"

[Setup]
AppId={{8F3A7C21-4D5E-4B9A-9C1F-2E7B6A3D5F80}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=installer
OutputBaseFilename=知识库_安装程序_{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
; 程序文件（整个 _internal 和 exe）
Source: "{#SourceDir}\{#AppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\知识库_cli.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#SourceDir}\icon.ico"; DestDir: "{app}"; Flags: ignoreversion

; 说明文档（给人和 AI 看）
Source: "{#SourceDir}\AI使用说明.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#SourceDir}\AGENTS.md"; DestDir: "{app}"; Flags: ignoreversion

[Dirs]
; 数据目录（安装到用户目录，默认就有写权限，不需要改 ACL）
Name: "{app}\data"
Name: "{app}\backups"

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\icon.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "立即运行 {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 卸载时保留 data（用户数据）和 backups，避免误删
Type: files; Name: "{app}\icon.ico"
Type: dirifempty; Name: "{app}\_internal"
Type: dirifempty; Name: "{app}\backups"
Type: dirifempty; Name: "{app}\data"
Type: dirifempty; Name: "{app}"
