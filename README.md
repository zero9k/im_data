# IM Data - 凡人修仙传数据结构化系统

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.8+-blue.svg" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/Flask-2.0+-green.svg" alt="Flask 2.0+">
  <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT">
</p>

<p align="center">
  <b>用 AI 把《凡人修仙传》小说变成结构化数据</b>
</p>

> 🎮 本项目是「凡人修仙传 AI 驱动 MUD 游戏」的第一步——将小说文本转化为 AI 可理解的结构化数据。

## ✨ 项目亮点

- 📚 **处理 358 章小说**，提取 **2067 个实体**、**2377 条关系**、**966 个事件**
- 🤖 **LLM 驱动**：集成大语言模型进行命名实体识别(NER)和关系抽取
- 🎨 **仙侠风格 Web 界面**：毛玻璃效果、动态光斑、金色配色，修仙也要有排面
- ⏸️ **断点续传**：处理中断可从检查点恢复，不用担心"走火入魔"
- 📊 **实时进度**：处理进度实时显示，随时掌握"修仙"进度

## 🚀 快速开始

### 环境要求

- Python 3.8+
- 支持 UTF-8 编码的文本文件

### 安装依赖

```bash
pip install -r requirements.txt
```

### 启动服务

```bash
python server/app.py
```

访问 http://localhost:5002 即可使用 Web 界面。

## 📖 使用流程

1. **配置 LLM**：在设置面板配置你的 LLM API（支持 OpenAI、Claude、自定义等）
2. **上传小说**：上传《凡人修仙传》txt 文件（支持自动编码检测和转换）
3. **开始处理**：点击"开始处理"，AI 开始"修仙"（提取实体和关系）
4. **查看结果**：在数据面板查看提取的角色、门派、功法、关系等信息

## 🏗️ 系统架构

```
im_data/
├── server/                 # Flask 后端 API
│   └── app.py             # 主服务入口
├── web/                   # 前端界面
│   ├── index.html         # 主页面
│   └── app.js             # 前端逻辑
├── utils/                 # 工具模块
│   ├── text_processing/   # 文本预处理
│   ├── data_extraction/   # 数据提取（实体、关系）
│   └── llm/               # LLM 服务封装
├── config/                # 配置文件
├── data/                  # 数据存储
│   ├── checkpoints/       # 处理检查点
│   └── processed/         # 处理结果
└── requirements.txt       # 依赖列表
```

## 📊 数据处理成果

| 数据类型 | 数量 | 说明 |
|---------|------|------|
| 实体 | 2,067 | 角色、地点、门派、功法、物品等 |
| 关系 | 2,377 | 师徒、朋友、敌人、同门、情侣等 |
| 事件 | 966 | 战斗、突破、寻宝、结仇、结盟等 |
| 章节 | 358 | 《凡人修仙传》人界篇全部章节 |

## 🎯 核心功能

### 1. 智能文本处理
- 自动检测文件编码（GBK、BIG5、UTF-8 等）
- 自动转换为 UTF-8 编码
- 智能章节分割，适应 LLM Token 限制

### 2. LLM 驱动的数据提取
- **命名实体识别(NER)**：识别人物、地点、门派、功法、法宝
- **关系抽取**：分析人物之间的关系（师徒、敌对、朋友等）
- **事件提取**：提取小说中的关键事件

### 3. 任务管理
- 支持暂停、恢复、取消任务
- 断点续传：从检查点恢复处理
- 错误处理：API 失败时停止并返回清晰错误信息

### 4. 数据可视化
- 实体分布统计
- 关系网络展示
- 事件时间线
- 章节处理进度

## 🛠️ 技术栈

- **后端**：Python + Flask
- **前端**：HTML5 + CSS3 + JavaScript（原生，无框架依赖）
- **LLM**：支持 OpenAI、Claude、自定义 API
- **数据处理**：正则表达式 + LLM NER

## 📝 配置说明

在 `config/settings.json` 中配置 LLM：

```json
{
  "llmService": "custom",
  "apiKey": "your-api-key",
  "modelName": "your-model-name",
  "baseUrl": "https://api.your-llm-provider.com/v1"
}
```

支持的 LLM 服务类型：
- `openai` - OpenAI GPT 系列
- `claude` - Anthropic Claude 系列
- `custom` - 自定义 OpenAI 兼容 API

## 🤝 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 详见 [LICENSE](LICENSE) 文件

## 🙏 致谢

- 《凡人修仙传》作者：忘语
- TRAE SOLO：让 AI 编程变得简单高效

## 🔗 相关链接

- [TRAE 官方社区](https://forum.trae.cn)
- [SOLO 挑战赛](https://forum.trae.cn/c/35-category/35)

---

<p align="center">
  <i>修仙之路漫漫，AI 助你一臂之力 🗡️</i>
</p>
