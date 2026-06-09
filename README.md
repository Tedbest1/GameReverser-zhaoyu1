# GameReverser@zhaoyu18

H5 游戏通用逆向工具 — 支持 Cocos Creator / Pixi.js / Phaser / Egret / LayaAir / Three.js / Unity WebGL

## 使用方法

### 方式一：打包成 EXE 后使用（推荐）

1. 在 Windows 上安装 Python 3.9+
2. 双击 `build_exe.bat` 自动打包
3. 生成的 `dist/GameReverser@zhaoyu18.exe` 就是最终工具
4. 双击运行 EXE

### 方式二：直接运行 Python 源码

```bash
pip install -r requirements.txt
python main.py
```

## 工具使用流程

1. 点击 **🔗 启动Chrome** — 工具自动启动带调试端口的 Chrome
2. 在弹出的 Chrome 中打开游戏链接
3. 点击 **📡 连接页面** — 工具连接到游戏页面并开始监听
4. **在游戏中正常操作**（Spin、触发奖金等）— 工具后台实时抓包
5. 点击 **🔍 开始分析** — 工具自动提取所有数据
6. 在左侧分类导航中查看各项数据
7. 点击 **📁 导出全部** — 导出完整报告到本地文件夹

## 导出内容

```
output/
├── engine/          引擎与渲染信息
├── scene/           场景树、组件、Spine、粒子系统、游戏状态
├── globals/         全局变量扫描
├── render/          WebGL 渲染状态、着色器、截图
├── audio/           音频系统状态
├── network/         网络抓包（HTTP + WebSocket + Spin 二进制）
├── storage/         Cookie / LocalStorage
├── scripts/         所有 JS 脚本源码
├── assets/          所有资源文件
├── report.json      完整汇总
└── stats.json       统计摘要
```

## 支持的引擎

| 引擎 | 检测 | 场景树 | 资源 | 组件参数 | 动画 |
|------|------|--------|------|---------|------|
| Cocos Creator 2.x | ✅ | ✅ 完整 | ✅ 完整 | ✅ 完整 | ✅ Spine+粒子 |
| Cocos Creator 3.x | ✅ | ✅ | ✅ | ✅ | ✅ |
| Pixi.js | ✅ | ✅ 显示树 | ✅ 纹理缓存 | ✅ | ✅ |
| Phaser 2/3 | ✅ | ✅ | ✅ Cache | ✅ | ✅ |
| Egret | ✅ | ✅ | ✅ | ✅ | ✅ DragonBones |
| LayaAir | ✅ | ✅ | ✅ | ✅ | ✅ |
| Three.js | ✅ | ✅ 3D 场景图 | ✅ 材质纹理 | ✅ | - |
| Unity WebGL | ✅ | ❌ | ✅ Build 文件 | ❌ | ❌ |
| 未知引擎 | ✅ | - | ✅ Performance API | - | - |

所有引擎均支持：**网络抓包** / **JS 源码提取** / **全局变量扫描** / **WebGL 状态** / **资源 URL 导出**

## 已验证功能（实测通过）

以 PG SOFT《黄金摇钱树》(Cocos Creator 2.4.14) 为例，成功提取：

| 数据类型 | 数量 |
|---------|------|
| 场景节点 | 647 |
| 组件实例 | 630 |
| 引擎资源 | 1082（850 SpriteFrame + 73 Texture2D + 74 AnimationClip + 17 SkeletonData + 33 Prefab + 10 Material + 10 AudioClip + ...） |
| System.js 模块 | 31 |
| 全局变量 | 1358（自动分类） |
| 资源 URL | 250 |
| JS 脚本 | 20 个，共 11.6 MB 源码 |
| Spine 动画 | 1 实例，51 个动画 |
| 粒子系统 | 9 个 |
| 导出文件 | 39 个，共 18.6 MB |
| 交叉引用 | 1750 条 |

## 项目结构

```
game-reverser/
├── main.py                           # 入口文件
├── src/
│   ├── core/
│   │   ├── cdp_client.py             # CDP WebSocket 通信
│   │   ├── chrome_launcher.py        # Chrome 自动检测+启动
│   │   ├── engine_detector.py        # 13 种引擎自动检测
│   │   ├── network_monitor.py        # 网络抓包（HTTP + WS）
│   │   ├── analyzer.py               # 主编排器
│   │   └── exporter.py               # 结构化导出 + 交叉引用
│   ├── engines/
│   │   ├── cocos_creator_2x.py       # Cocos Creator 深层提取
│   │   ├── pixi.py                   # Pixi.js 提取
│   │   ├── phaser3.py                # Phaser 3 提取
│   │   ├── egret.py                  # 白鹭引擎提取
│   │   ├── layaair.py                # LayaAir 提取
│   │   └── threejs.py                # Three.js 提取
│   ├── extractors/
│   │   └── common_extractor.py       # 通用提取（JS/全局变量/WebGL/音频/存储）
│   └── gui/
│       └── app.py                    # PyQt5 GUI 主窗口
├── build_exe.bat                     # Windows 打包脚本
├── build_exe.py                      # Python 打包脚本
├── requirements.txt                  # 依赖
├── DESIGN.md                         # 完整设计文档
└── README.md                         # 本文件
```
