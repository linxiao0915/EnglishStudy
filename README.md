# EnglishStudy

把英文课文变成逐句听写，把生词表变成每天的复习卡片。EnglishStudy 面向中文学习者，在本机浏览器中运行，学习进度、教材和录音保存在自己的电脑上。

*A local-first English learning app for Chinese speakers, built with Vue 3, FastAPI and SQLite.*

**[下载 Windows 安装包（x64）](https://github.com/linxiao0915/EnglishStudy/releases/download/v1.0.0/EnglishStudy-1.0.0-Windows-x64-Setup.exe)** · [版本说明和 SHA256](https://github.com/linxiao0915/EnglishStudy/releases/tag/v1.0.0)

[安装与启动](#安装与启动) · [功能地图](#功能地图) · [使用教程](#使用教程) · [运行截图](#运行截图) · [备份与更新](#备份与更新) · [常见问题](#常见问题) · [开发与测试](#开发与测试)

[![学习路径总览中的今日计划、进行中的词书与教材、课程进度](docs/screenshots/home.png)](docs/screenshots/home.png)

**第一次体验**可以从「学习路径总览」选一篇示例阅读。想用自己的资料，可以直接试试[导入词书](#导入词书)或[制作双语教材](#制作双语教材)。本文截图来自公开版的独立演示档案，点击图片可查看原图。

## 安装与启动

### Windows 一键安装（推荐）

适用于 Windows 10 / 11 x64。内含 Python、应用依赖、编译好的网页、122 个示例课包和 34 段示例音频。无需安装 Git、Python 或 Node.js。

1. 从 [GitHub Releases](https://github.com/linxiao0915/EnglishStudy/releases/latest) 下载文件名以 `Windows-x64-Setup.exe` 结尾的安装包。页面底部的 Source code 压缩包供开发使用。
2. 双击安装包，点击「安装」。如果系统缺少 Visual C++ 运行库，安装程序会调用随附的微软安装器，可能需要管理员确认。此版本的应用安装包未做代码签名，请核对发布页的 SHA256。
3. 安装完成后选择「立即打开 EnglishStudy」，或双击桌面图标。程序自动在默认浏览器中打开本机学习页面，8010 端口被占用时会自动换用空闲端口。
4. 若需完整词典、句子精析、跟读转写和神经语音，打开 **开始菜单 → EnglishStudy → 下载离线扩展模型**。联网下载 ECDICT、spaCy、Whisper 和 Kokoro 后，从开始菜单选择「停止 EnglishStudy」，再双击桌面图标。中断后可再次运行下载入口。请遵守各资源的许可。
5. 关闭网页不会停止本机服务。退出或更新前请使用「停止 EnglishStudy」。在 Windows「已安装的应用」中卸载后，学习数据仍保留在 `%LOCALAPPDATA%\EnglishStudy`。开始菜单的「学习数据目录」可直接打开此位置。

安装版使用 Kokoro 和 Windows 英语系统语音。系统未安装英语语音且尚未下载模型时，可以播放随附音频，动态朗读需先下载模型。Piper 仅在源码版提供。安装版日常备份请使用应用内的「设置 → 数据备份与离线缓存治理」，升级时先备份，再运行新版安装包。

### 从源码安装（开发者选用）

以下脚本和文末的命令行更新、恢复步骤适用于源码版。已使用安装包的用户可直接跳到[使用教程](#使用教程)。

### 1. 准备 Windows 环境

推荐 Windows 10 / 11，在 PowerShell 中操作。先安装 [Git](https://git-scm.com/downloads/win)、[Python 3.12](https://www.python.org/downloads/windows/) 和 [Node.js 22](https://nodejs.org/en/download)（含 npm）。安装 Python 时勾选加入 PATH。重新打开 PowerShell，逐行确认能看到版本号。

```powershell
git --version
python --version
node --version
npm.cmd --version
```

首次安装需要联网下载依赖。即使跳过模型，准备示例音频时也会用到 Windows 系统语音，请确保系统已安装英语语音。建议选择有写入权限、路径较短且不含空格的目录。

### 2. 下载源码并选择安装方式

```powershell
git clone https://github.com/linxiao0915/EnglishStudy.git
cd EnglishStudy
```

以下两种方式**任选一种**。后续命令均在包含 `scripts`、`frontend`、`backend` 的项目根目录执行。

**快速安装**适合先体验课程、导入教材、练习词汇和写作纠错。可在之后补装模型。

```powershell
.\scripts\setup.ps1 -SkipModels -NoPause
```

**完整安装**会额外尝试下载离线词典、语音和句法模型。请为模型文件与下载缓存预留空间。

```powershell
.\scripts\setup.ps1 -NoPause
```

安装脚本会创建 `backend/.venv`、安装 Python 依赖、构建前端、准备课包音频并初始化 SQLite。看到 `Setup complete!` 后继续。模型下载失败时基础安装仍可能完成，可按第 4 步核对。

### 3. 启动并打开学习页面

```powershell
.\scripts\start.ps1 -NoPause
```

浏览器打开 [http://127.0.0.1:8010](http://127.0.0.1:8010)。在顶部选择学习档案，在左侧选择课程。下次使用可直接双击 `EnglishStudy-StartStop.bat` 启停默认端口的服务，无需重复安装。

关闭浏览器后服务可能仍在运行。需要停服时执行以下命令。

```powershell
.\scripts\stop.ps1 -NoPause
```

### 4. 按需补装并检查离线资源

快速安装后如需下列功能，先停止服务，再执行下载和启动命令。已完整安装的用户可直接检查状态。

```powershell
.\backend\.venv\Scripts\python.exe .\scripts\download_offline_models.py
.\scripts\start.ps1 -NoPause
```

下载器会尝试 Hugging Face 镜像和官方源，资源存放在 `data/models/`。在 PowerShell 中检查运行状态，也可直接打开[健康检查页面](http://127.0.0.1:8010/api/health)。

```powershell
Invoke-RestMethod http://127.0.0.1:8010/api/health
```

| 返回字段 | 如何判断 |
| --- | --- |
| `status` | `ok` 表示服务已响应 |
| `ecdict_ready` | 为真时可用 ECDICT 补全匹配词条的音标和释义 |
| `offline_tts_ready`、`offline_accents` | 检查本地合成语音及可用口音，顶部可选美音或英音 |
| `offline_asr_ready` | 为真时可用 Whisper 转写录音或为无字幕音频生成字幕 |
| `syntax_ready` | 为真时可用 spaCy 做词法和句法分析 |

Harper 拼写与语法检查在浏览器中运行。作文和口语的 Ollama 辅助功能需要另行部署本地模型，可按需配置。

## 功能地图

公开版提供 **122 个示例课包**，包括音标拼读 16 个、词汇 4 个、语法 42 个、阅读 22 个、听力 22 个、口语 16 个。不同档案按学段显示可用内容。

| 页面 | 可以怎样练习 |
| --- | --- |
| 学习路径总览 | 查看今日任务和课程进度，接着上次的词书或教材继续学习 |
| 复习中心 | 按 FSRS 排期复习到期卡片，集中练习今日错词或困难词 |
| 1. 音标拼读 | 看音标与字母组合，听示范音，拆分单词并录音模仿 |
| 2. 单词训练 | 按单元练习单词辨义、拼写和跟打，结合发音记忆 |
| 3. 语法专题 | 对照五大基本句型和 16 种时态，查看结构、双语例句和易错点 |
| 4. 阅读理解 | 限时作答、逐句查词，读完再展开全文译文核对理解 |
| 5. 听力精听 | 调整语速、循环单句，从盲听过渡到看英文和中英对照 |
| 6. 口语跟读 | 听示范、录音回放，利用离线转写检查漏读或读错的词 |
| 我的词书 | 导入自己的词表，预览释义、划分单元、设置每日新词量 |
| 我的教材 | 用文章、电子书或音频建课，在精读、精听、听写、跟读、单词提取和阅读理解间切换 |
| 写作纠错 | 检查拼写和语法，逐条查看建议，保存并对比修改前后的版本 |
| 句子精析 | 把一段英文拆成句子，查看词性、主干、从句和依存关系，收藏长难句 |
| 学习看板 | 查看近 90 天学习记录、复习卡片状态和错题分布 |
| 档案与设置 | 建立家庭成员档案，管理学段、家长锁和备份，切换亮白、护眼或暗黑主题 |

## 使用教程

### 导入词书

1. 在顶部选择「四六级 / 雅思托福 & 口语」档案，进入「我的词书 → 新建词书」。
2. 填写名称「校园英语 · 学术研究」，分类选「大学四级」，每单元 20 词，每天学习 10 个新词。
3. 把下面的单词粘贴进输入框，每行一个。点击「解析并预览」，检查单词和释义后选择「保存词书」。

```text
curiosity
experiment
discovery
evidence
observation
research
measure
compare
method
result
conclusion
library
```

也可以导入 TXT、CSV、TSV、Anki 文本、JSON 或 Excel（`.xls` / `.xlsx`，读取首个工作表）。文件上限 10 MB，最多 10,000 词。已有释义时可按「单词、音标、释义、例句」排列，每列用 Tab 分隔。只提供单词时，建议先安装 ECDICT。

[![校园英语词书中的每日进度、练习模式、音标、释义与例句](docs/screenshots/wordbook.png)](docs/screenshots/wordbook.png)

打开词书，选择「学习新词」。可以先看英文选中文，再改用看中文拼英文、听音辨词、键盘跟打或例句填空。没有合适例句时，系统会改用其他题型。

### 复习学过的单词

首次作答后，进入「复习中心」。先回忆答案，按 `Space` 翻面，按 `R` 听发音，再按 `1` 到 `4` 选择忘了、模糊、记得或轻松。FSRS 根据评分安排下次复习。没有到期卡片时，可切换到今日错词或困难词。

同一档案中，不同词书里的相同单词共用复习排期。把词书移入回收站会保留已有排期。

### 制作双语教材

进入「我的教材 → 新建教材 → 粘贴英文文章 / 课文建课」。填写标题 `Campus Life · The Library Garden`，学段选 `CET4`。将英文和对应译文交替放在相邻两行。

```text
Our library has a small garden behind the reading room.
阅览室后面有一座小花园。
Students who need a quiet place often study there.
需要安静环境的同学常在那里学习。
Last spring, we planted mint beside the benches.
去年春天，我们在长椅旁种了薄荷。
Now the garden smells fresh after every rain.
现在每次雨后，花园里都散发着清香。
```

点击「一键生成互动精读与听写课包」，打开「精读 → 中英双语精读」核对分句。接着切换到精听，循环播放第二句，试着听写，再回到原文检查。下次从「我的教材」重新打开即可续学。相同学段的档案可以使用同一份教材，各自记录进度。

[![自制双语教材中的四组英汉句子和六种练习入口](docs/screenshots/materials.png)](docs/screenshots/materials.png)

- **已有音频**可选择「上传音频建精听课」，上传 MP3、WAV、M4A、WebM 或 OGG。有字幕时搭配 SRT，没有字幕时先确认 `offline_asr_ready` 为真，再用 Whisper 生成并核对字幕。
- **已有电子书**可导入 EPUB、TXT 或 Markdown，按章节选择学习内容。

### 分析长难句

打开「句子精析」，粘贴下面的例句或一整段英文，点击「开始词法与句法精析」。

> The students who joined the science club designed a simple experiment to measure air quality.

先找主干 **The students designed a simple experiment**，再看 `who joined the science club` 如何修饰 `students`，以及 `to measure air quality` 如何说明实验目的。展开句法树查看各词之间的关系，点击「收藏长难句」留待复习。自动分析可能有误，遇到歧义请结合上下文判断。

[![暗黑主题中的句子主干、定语从句、目的状语和交互句法树](docs/screenshots/syntax.png)](docs/screenshots/syntax.png)

### 练习阅读、跟读和写作

- **阅读**　从「阅读理解」选择课文，点击「开启考场计时」，先独立答题，再用「查看全文译文」和句子分析定位理解偏差。
- **跟读**　在「口语跟读」播放示范，点击「开始跟读录音」并允许浏览器访问麦克风。读完选择「停止并保存录音」，回放后做离线发音核对。识别文本适合检查漏词，不能替代音素级发音评估。
- **写作**　进入「写作纠错」，粘贴作文或点击「加载含错例句」，选择「开始语法与拼写纠错（Harper）」。逐条核对建议，修改前后分别保存版本，便于回看。

## 运行截图

| 小学档案 · 每日任务与成长记录 | 音标拼读 · 短元音与示范发音 |
| --- | --- |
| [![小学档案 · 每日任务与成长记录](docs/screenshots/kids.png)](docs/screenshots/kids.png) | [![音标拼读 · 短元音与示范发音](docs/screenshots/phonics.png)](docs/screenshots/phonics.png) |

| 语法专题 · 16 种时态对照 | 阅读理解 · 计时与全文译文 |
| --- | --- |
| [![语法专题 · 16 种时态对照](docs/screenshots/grammar.png)](docs/screenshots/grammar.png) | [![阅读理解 · 计时与全文译文](docs/screenshots/reading.png)](docs/screenshots/reading.png) |

| 听力精听 · 单句循环与双语对照 | 口语跟读 · 示范播放与录音 |
| --- | --- |
| [![听力精听 · 单句循环与双语对照](docs/screenshots/listening.png)](docs/screenshots/listening.png) | [![口语跟读 · 示范播放与录音](docs/screenshots/speaking.png)](docs/screenshots/speaking.png) |

| 写作纠错 · Harper 修改建议 | 复习中心 · 翻面与四档评分 |
| --- | --- |
| [![写作纠错 · Harper 修改建议](docs/screenshots/writing.png)](docs/screenshots/writing.png) | [![复习中心 · 翻面与四档评分](docs/screenshots/review.png)](docs/screenshots/review.png) |

<details>
<summary>学习看板 · 新档案的学习记录和卡片分布</summary>

[![学习看板 · 新档案的学习记录和卡片分布](docs/screenshots/stats.png)](docs/screenshots/stats.png)

</details>

## 备份与更新

日常可在「设置 → 数据备份与离线缓存治理」下载**轻量个人数据备份**，包含 SQLite 数据库、录音和自制教材。迁移或更新前建议选择**完整全量备份包**，包含所有课包。另将备份复制到项目目录之外。

也可以使用以下脚本停服并备份。确认备份成功后再更新，若 Git 提示本地修改冲突，请先保留自己的改动。

```powershell
.\scripts\backup.ps1 -NoPause
```

```powershell
git pull --ff-only
.\scripts\setup.ps1 -SkipModels -NoPause
.\scripts\start.ps1 -NoPause
```

<details>
<summary>从完整备份恢复到另一份已安装的项目</summary>

**恢复会替换目标目录里的数据库、录音和整个课包目录。** 轻量包没有内置课程，用它直接覆盖会导致这些课程缺失。建议在独立安装目录中使用完整包验证，保留原目录和备份。

确认目标服务已停止、目标端口不再监听，再将下面的 ZIP 路径换成自己的完整备份路径。恢复成功后重新启动，核对档案、课包和录音。模型需要单独准备。

```powershell
.\scripts\stop.ps1 -NoPause
Get-NetTCPConnection -LocalPort 8010 -State Listen -ErrorAction SilentlyContinue
```

```powershell
.\scripts\restore.ps1 -Archive 'D:\Backups\EnglishStudy-full.zip' -NoPause
.\scripts\start.ps1 -NoPause
```

</details>

## 常见问题

| 现象 | 处理方法 |
| --- | --- |
| 找不到 `python` 或 `npm` | 重开 PowerShell，运行 `where.exe python` 和 `where.exe npm`，确认命令指向已安装的版本 |
| PowerShell 禁止执行脚本 | 先检查脚本内容。在设备策略允许时，可用 `powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\setup.ps1 -SkipModels -NoPause` 单次运行 |
| 安装停在音频准备阶段 | 检查 Windows 的英语语音包和系统语音播放，确认可用后重新运行安装脚本 |
| 8010 端口已占用 | 先确认应用是否已启动。若是其他程序占用，用 `.\scripts\start.ps1 -Port 8020 -NoPause` 启动，并将页面和健康检查地址的端口换为 `8020` |
| 查词、转写或句法分析不可用 | 对照健康检查字段，检查网络和磁盘空间，重新执行模型下载并重启服务 |
| 无法跟读录音 | 用本机 `127.0.0.1` 地址打开页面，检查浏览器站点权限与 Windows 麦克风权限 |
| 更新后界面仍是旧版 | 确认前端构建成功，按 `Ctrl + F5` 强制刷新页面 |

## 本地数据与发布范围

- 服务默认仅监听本机回环地址。档案和家长锁用于家庭学习管理，请勿将服务直接暴露到公网。
- 数据库、录音、缓存和脚本备份位于 `data/`，自制课包位于 `content/packs/custom-*/`。分享前请检查待提交文件，尤其是自行导入或生成的资料。
- 个人教材、历史学习数据、录音、模型权重、教材原始文件和历年真题库不随仓库分发。两份真题写作 JSON 保留空数组，应用仍提供内置练习题。
- 请使用自有或获准使用的材料。云端语音合成默认关闭，启用后会把文字发送给外部服务。

## 开发与测试

后端在 `backend/app`，前端在 `frontend/src`。完成安装后，在新的 PowerShell 窗口从项目根目录执行。下面的命令将示例课包复制到临时目录，测试不会直接写入日常学习目录。缺少模型时，部分集成测试会跳过。

```powershell
npm.cmd --prefix frontend run build
$testRoot = Join-Path $env:TEMP ("EnglishStudy-test-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $testRoot | Out-Null
$env:PYTHONPATH = "$PWD\backend"
$env:ENGLISH_STUDY_DATA_DIR = Join-Path $testRoot "data"
$env:ENGLISH_STUDY_PACKS_DIR = Join-Path $testRoot "packs"
Copy-Item .\content\packs $env:ENGLISH_STUDY_PACKS_DIR -Recurse
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -q
```

测试结束后关闭该窗口，避免临时环境变量影响正常启动。

## 许可与致谢

本项目自有源代码采用 [MIT 许可证](LICENSE)。依赖及第三方内容沿用各自的授权条件。

- [Word Atlas contributors](https://github.com/designfuchen/word-atlas) 的词库与插画按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供，见[来源说明](content/word-atlas/README.md)和[内容许可](content/word-atlas/CONTENT_LICENSE.md)。
- 项目使用 [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs)、[Harper](https://github.com/Automattic/harper) 与 [spaCy](https://github.com/explosion/spaCy)。可选语音和词典资源包括 Piper、Kokoro、faster-whisper 和 ECDICT，下载及使用前请查看相应项目与模型的许可。
