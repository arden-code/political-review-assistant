# 思政刷题助手

离线毛泽东思想概论复习工具，包含 1403 道题、智能复习、熟题标记、错题筛选、单元进度和答案解析。

## 启动

Windows 下双击 `思政刷题助手.exe`，保持 `questions.json` 与程序在同一目录。首次使用会在同目录创建复习数据库。

也可使用 Python 运行 `python app.py`，需要 Python 3 和 Tkinter。

## 开发

题库保存在 `questions.json`，作答逻辑和界面位于 `app.py`。解析规则及逐题说明分别位于 `generate_explanations.py` 和 `judgment_notes.py`。生成脚本会改写题库，请先备份并检查变更。

运行 `python selftest.py` 执行独立临时数据库测试。测试需要桌面环境。

安装 PyInstaller 后可执行 `python -m PyInstaller --onefile --windowed --name 思政刷题助手 app.py`。将 `dist/思政刷题助手.exe` 与 `questions.json` 放在同一目录运行。

个人复习数据库、备份和缓存不纳入版本管理。迁移个人进度时请使用软件的备份与恢复功能。
