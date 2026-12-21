# 自制汕头大学脑力奥运升级版

汕头大学毛泽东思想概论复习用思政刷题助手。

面向毛泽东思想概论课程复习的 Windows 离线刷题工具，内置 1403 道题。支持智能复习、错题筛选、单元进度和逐题解析。

## 快速开始

从仓库下载 [思政刷题助手.exe](https://github.com/arden-code/political-review-assistant/raw/main/%E6%80%9D%E6%94%BF%E5%88%B7%E9%A2%98%E5%8A%A9%E6%89%8B.exe) 和 [questions.json](https://github.com/arden-code/political-review-assistant/blob/main/questions.json)，或在 GitHub 的 Code 菜单选择 Download ZIP。

解压后将 EXE 和 `questions.json` 放在同一文件夹，双击 EXE 启动。软件会在同目录保存个人复习进度，无需账号或网络。

## 复习功能

- 智能复习安排新题和复习题，手动标记的熟题会退出智能复习。
- 按单元、题型或题干筛选，查看单元剩余题数和完成提示。
- 错题本支持按累计答错至少 1、3、5 次筛选。
- 单选和多选可打乱选项，判断题保持原顺序。
- 提交后显示逐题知识点解析。多选题说明排除项的原因，错误判断题指出具体错误及正确表述。正确判断题省略解析。
- 保存答题记录和笔记，支持备份、恢复及 CSV 导出。

## 数据与题库

个人记录保存在本地 `复习数据.db`。迁移进度时使用软件的备份和恢复功能。仓库不包含个人作答数据库。

题库包含 567 道单选、290 道多选和 546 道判断题。部分原题存在重复选项或题型标注差异，相关备注保留在题库中。解析供复习参考，遇到有争议的题目请结合课程教材核对。

## 从源码运行

需要 Python 3 和 Tkinter。在项目目录运行 `python app.py`。

运行 `python selftest.py` 可在独立临时数据库上执行测试。测试需要桌面环境。

安装 PyInstaller 后，运行 `python -m PyInstaller --onefile --windowed --name 思政刷题助手 app.py` 打包。将生成的 EXE 与 `questions.json` 放在同一目录。

## 项目文件

- `app.py` 包含界面、判分和复习逻辑。
- `questions.json` 保存题目、答案及解析。
- `judgment_notes.py` 保存错误判断题的逐题说明。
- `choice_notes.py` 保存全部单选题和多选题的逐题解析。
- `generate_explanations.py` 生成解析并改写题库，修改前请备份。
- `使用说明.txt` 提供更多操作说明。

欢迎通过 Issues 反馈题号、疑似错误及教材依据。
