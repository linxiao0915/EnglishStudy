# Windows 安装包构建

以下为维护者步骤。普通用户请使用 [Releases](https://github.com/linxiao0915/EnglishStudy/releases/latest)。

在 Windows x64 上使用 Python 3.12、Node.js 22、PowerShell 7 和 .NET Framework 4.x 的 C# 编译器。先按仓库说明在源码环境安装依赖与语音模型。使用项目目录以外的全新暂存目录，构建时不要复制本机数据库、录音或整个工作区。

暂存目录中准备以下官方文件，核对下载来源、签名和文件哈希。

| 路径 | 内容 |
| --- | --- |
| `runtime/` | [Python 3.12.10 embeddable amd64](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip) 解压后的内容 |
| `inno/ISCC.exe` | [Inno Setup 6.7.4](https://github.com/jrsoftware/issrc/releases/tag/is-6_7_4) 编译器和配套文件 |
| `vc_redist.x64.exe` | [Microsoft Visual C++ x64 Redistributable](https://aka.ms/vs/17/release/vc_redist.x64.exe) |

从干净的 Git 提交导出公开课程和源码。在仓库根目录执行以下命令，将第一行替换为暂存目录。

```powershell
$b = 'D:\EnglishStudyBuild'
git archive --format=zip -o "$b/src.zip" HEAD backend/app content frontend scripts/download_offline_models.py LICENSE
Expand-Archive "$b/src.zip" "$b/src"
npm.cmd --prefix "$b/src/frontend" ci --no-audit --no-fund
npm.cmd --prefix "$b/src/frontend" run build
$python = (Resolve-Path backend/.venv/Scripts/python.exe).Path
& $python -m pip install --only-binary=:all: --no-compile --target "$b/packages" -r packaging/windows/runtime.txt
$env:PYTHONPATH = "$b/src/backend"
& $python packaging/windows/audio.py $b ./data/models
./packaging/windows/compile.ps1 $b
Get-FileHash "$b/out/*.exe"
```

生成的安装程序位于 `out/`。发布前检查用户目录隔离、端口占用、首次启动、模型下载、朗读和卸载保留数据。发布新版本时同步修改 `setup.iss` 的版本号和主页下载链接。
