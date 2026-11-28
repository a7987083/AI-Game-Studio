# AI-Game-Studio

面向所有 AI 游戏开发者的公开技能资源库。保留原作者、版本和授权，不绑定 AI 厂商、引擎或发布平台。

## 下载

[GitHub Releases](https://github.com/a7987083/AI-Game-Studio/releases) — 下载 AI-Game-Studio-v0.1-source.zip。V0.1.0 已发布五套源码；V0.1.1 配置六套源码及一套外部获取入口，实际以 Release 清单为准。

解压新版 ZIP 后运行 python download-external.py，直接从 Yuki001 的上游下载第七套原始 ZIP（不会将它重新发布，也不会执行或安装上游代码）。无需 Python 时参见 EXTERNAL.md。

## 来源与更新

- [七套来源](upstreams/collection.json)：固定 Commit、许可、源码范围和外部下载地址。
- [原始源码快照](https://github.com/a7987083/AI-Game-Studio/tree/skill-snapshots)：历史合集独立保存。
- [Actions](https://github.com/a7987083/AI-Game-Studio/actions)：每日检查候选版本；批准后更新 collection.json 并重新打包。不会盲目替换稳定版本。
- [第三方授权说明](THIRD_PARTY_NOTICES.md)

目前为源码集合预览版，不是已验收的通用安装器。保留各上游目录和技能说明；部分演示素材及可选组件未包含。不要直接执行未经审查的上游脚本。统一路由、依赖及安装兼容性、游戏生产验收属于后续工作。
