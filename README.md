# EnglishStudy

面向中文学习者的本地英语学习应用。可以把自己的文章、电子书、音频和词表做成练习，在浏览器里精读、听写、跟读、分析长难句，并通过 FSRS 安排复习。

EnglishStudy is a local-first English learning app for Chinese speakers. It combines a Vue 3 interface, a FastAPI backend, SQLite storage and optional offline language models.

## 快速开始

推荐 Windows 10/11、Python 3.12、Node.js 22、npm 和 Git。在 PowerShell 中运行以下命令。

```powershell
git clone https://github.com/linxiao0915/EnglishStudy.git
cd EnglishStudy
.\scripts\setup.ps1 -SkipModels -NoPause
.\scripts\start.ps1 -NoPause
```

打开 [本机学习页面](http://127.0.0.1:8010)。以后也可双击 `EnglishStudy-StartStop.bat` 启停服务。首次安装需要联网获取依赖，备课脚本会调用 Windows SAPI 生成部分示例音频。

### 配置离线模型

上面的快速安装会跳过模型。完整词典、神经语音朗读、跟读转写和句法精析需要额外资源。运行以下命令下载到 `data/models/`，完成后重启服务。也可在首次安装时省略 `-SkipModels`。

```powershell
.\backend\.venv\Scripts\python.exe scripts\download_offline_models.py
```

下载器会尝试 Hugging Face 镜像和官方源。请预留模型与下载缓存空间。Ollama 作文和口语辅助为可选项，需另行部署本地模型。

## 可以做什么

| 入口 | 用法 |
| --- | --- |
| 每日计划 | 按档案查看各学习模块、待复习词卡和当天任务 |
| 我的词书 | 粘贴单词，或导入 Excel、TXT、CSV、TSV、JSON，预览后分组练习 |
| 我的教材 | 导入文章、EPUB、Markdown、音频和 SRT，逐句练习并续学 |
| 句子精析 | 查看词性、句子主干、从句和依存结构 |
| 写作纠错 | 使用 Harper 在浏览器中检查拼写及语法，保存和对比版本 |
| 复习中心与学习看板 | 使用 FSRS 四档复习，查看学习记录和错题 |

例如，打开「我的词书 → 新建词书」，粘贴下面的三行并点击「解析并预览」。离线词典就绪后可自动补全匹配词的音标和释义。

```text
curiosity
experiment
discovery
```

## 本地数据与发布范围

- 默认监听本机回环地址。建议只在本机使用。档案和家长锁用于家庭学习管理，请勿将服务直接暴露到公网。
- 数据库、录音、缓存和备份位于 `data/`，自制课包位于 `content/packs/custom-*/`。分享前请检查待提交文件，尤其是自行导入或生成的资料。停服备份入口为 `scripts/backup.ps1`。
- 仓库包含 122 个示例课包。个人教材、历史学习数据、录音、模型权重、教材原始文件和历年真题库不随仓库分发。两份真题写作 JSON 保留空数组，应用仍提供内置练习题。
- 使用自有或获准使用的材料。开启云端语音合成会把文字发送给外部服务，默认关闭。

## 开发与测试

后端在 `backend/app`，前端在 `frontend/src`。从仓库根目录执行以下命令。测试使用单独的数据目录，模型集成测试在缺少相应模型目录时跳过。

```powershell
npm --prefix frontend run build
$env:PYTHONPATH = "$PWD\backend"
$env:ENGLISH_STUDY_DATA_DIR = Join-Path $env:TEMP ("EnglishStudy-test-" + [guid]::NewGuid())
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -q
Remove-Item Env:ENGLISH_STUDY_DATA_DIR
```

## 许可与致谢

本项目自有源代码采用 [MIT 许可证](LICENSE)。依赖及第三方内容沿用各自的授权条件。

- [Word Atlas contributors](https://github.com/designfuchen/word-atlas) 的词库与插画按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 提供，见[来源说明](content/word-atlas/README.md)和[内容许可](content/word-atlas/CONTENT_LICENSE.md)。
- 项目使用 [py-fsrs](https://github.com/open-spaced-repetition/py-fsrs)、[Harper](https://github.com/Automattic/harper) 与 [spaCy](https://github.com/explosion/spaCy)。可选语音和词典资源包括 Piper、Kokoro、faster-whisper 和 ECDICT，下载及使用前请查看相应项目与模型的许可。
