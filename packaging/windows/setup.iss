#define Version "1.0.0"
[Setup]
AppId=linxiao0915.EnglishStudy
AppName=EnglishStudy
AppVersion={#Version}
AppPublisher=linxiao0915
AppPublisherURL=https://github.com/linxiao0915/EnglishStudy
DefaultDirName={localappdata}\Programs\EnglishStudy
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableWelcomePage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
MinVersion=10.0
Compression=lzma2/fast
SolidCompression=yes
OutputDir={#Stage}\out
OutputBaseFilename=EnglishStudy-{#Version}-Windows-x64-Setup
WizardStyle=modern
SetupIconFile={#Stage}\EnglishStudy.ico
UninstallDisplayIcon={app}\EnglishStudy.ico
CloseApplications=no
AppMutex=Local\EnglishStudyDesktopRunning,Local\EnglishStudyModelsRunning

[Messages]
SetupWindowTitle=安装 %1
WizardReady=准备安装
ReadyLabel1=即将在当前用户下安装 [name]。程序自带运行环境和示例课程。
ReadyLabel2b=点击「安装」开始。离线扩展模型可在安装后从开始菜单下载。
ReadyMemoDir=安装目录
ButtonInstall=安装(&I)
ButtonFinish=完成(&F)
ButtonCancel=取消
WizardInstalling=正在安装
InstallingLabel=正在安装 [name]，请稍候。
StatusExtractFiles=正在解压程序和课程…
StatusCreateIcons=正在创建快捷方式…
StatusSavingUninstall=正在保存卸载信息…
StatusRunProgram=正在完成安装…
FinishedHeadingLabel=[name] 安装完成
FinishedLabel=双击桌面图标即可学习。关闭浏览器后，可从开始菜单选择「停止 EnglishStudy」。
SetupAppRunningError=请先从开始菜单停止 %1，并关闭离线资源下载窗口后再继续。
UninstallAppRunningError=请先从开始菜单停止 %1，并关闭离线资源下载窗口后再继续。

[Files]
Source: "{#Stage}\runtime\*"; DestDir: "{app}\runtime"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\packages\*"; DestDir: "{app}\packages"; Excludes: "\bin,\Scripts,\piper,\piper_tts,\piper_tts-*.dist-info,\CMakeLists.txt,\COPYING,__pycache__,*.pyc"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\src\backend\app\*"; DestDir: "{app}\backend\app"; Excludes: "__pycache__,*.pyc"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\src\frontend\dist\*"; DestDir: "{app}\frontend\dist"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\src\content\*"; DestDir: "{app}\content"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\src\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\src\scripts\download_offline_models.py"; DestDir: "{app}\scripts"; Flags: ignoreversion
Source: "desktop.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\EnglishStudy.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\Speak.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Stage}\notices\*"; DestDir: "{app}\notices"; Flags: recursesubdirs ignoreversion
Source: "{#Stage}\vc_redist.x64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall; Check: NeedsVC

[Icons]
Name: "{userdesktop}\EnglishStudy"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\desktop.py"""; IconFilename: "{app}\EnglishStudy.ico"; WorkingDir: "{app}"
Name: "{userprograms}\EnglishStudy\EnglishStudy"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\desktop.py"""; IconFilename: "{app}\EnglishStudy.ico"; WorkingDir: "{app}"
Name: "{userprograms}\EnglishStudy\停止 EnglishStudy"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\desktop.py"" --stop"; WorkingDir: "{app}"
Name: "{userprograms}\EnglishStudy\下载离线扩展模型"; Filename: "{app}\runtime\python.exe"; Parameters: "-B -X utf8 ""{app}\desktop.py"" --models"; WorkingDir: "{app}"
Name: "{userprograms}\EnglishStudy\学习数据目录"; Filename: "{localappdata}\EnglishStudy"

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/install /passive /norestart"; Verb: "runas"; Flags: shellexec waituntilterminated; Check: NeedsVC
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\desktop.py"""; Description: "立即打开 EnglishStudy"; WorkingDir: "{app}"; Flags: postinstall nowait skipifsilent

[Code]
function NeedsVC: Boolean;
begin
  Result := not FileExists(ExpandConstant('{sys}\msvcp140.dll')) or
            not FileExists(ExpandConstant('{sys}\vcruntime140_1.dll'));
end;
