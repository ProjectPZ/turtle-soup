# Git 部署指南

## 第一次部署：把 turtle-soup 加到 clawbot 项目

在 VSCode 终端中执行：

```bash
# 1. 进入你的 clawbot 项目根目录
cd /path/to/your/clawbot

# 2. 把下载的 turtle-soup 文件夹复制进去
#    （从 Claude 下载后拖进去，或者用 cp 命令）
#    最终结构应该是：
#    clawbot/
#    ├── turtle-soup/
#    │   ├── SKILL.md
#    │   ├── README.md
#    │   ├── puzzles/
#    │   │   └── classic.txt
#    │   └── scripts/
#    │       ├── __init__.py
#    │       ├── puzzle_parser.py
#    │       └── game_engine.py
#    └── ...你原有的文件

# 3. 添加所有新文件
git add turtle-soup/

# 4. 提交
git commit -m "feat: 添加海龟汤游戏 skill"

# 5. 推送
git push origin main
```

## 后续更新题库（两种方式）

### 方式 A：聊天框粘贴（推荐，最省事）
直接在 bot 聊天框里粘贴题目，bot 自动追加到 puzzles/user_added.txt。
粘贴后 bot 会回复录入结果。
如果你的阿里云服务器上 puzzles/ 目录有写权限，题目会实时生效。

但注意：聊天框粘贴的题目只保存在服务器本地文件系统上。
如果你重新部署或重建容器，这些题目会丢失。
所以建议定期把服务器上的 user_added.txt 同步回 git。

### 方式 B：VSCode 编辑后 git push（持久化）
```bash
# 1. 打开或新建 txt 文件
code turtle-soup/puzzles/新分类.txt

# 2. 粘贴题目（只要包含"汤面"和"汤底"关键词就行）

# 3. 推送
git add turtle-soup/puzzles/
git commit -m "feat: 添加新题目"
git push origin main
```

### 方式 A+B 结合（最佳实践）
1. 平时用聊天框粘贴，快速录入
2. 定期从服务器拉取 user_added.txt 同步到 git
```bash
# 从服务器下载最新题库
scp yourserver:/path/to/clawbot/turtle-soup/puzzles/user_added.txt \
    ./turtle-soup/puzzles/user_added.txt

# 提交
git add turtle-soup/puzzles/user_added.txt
git commit -m "sync: 同步聊天录入的题目"
git push origin main
```

## 注意事项

1. puzzles/ 下的 .txt 文件名随意，可以按分类命名
2. 一个文件里可以放任意多道题
3. 重复题目会自动去重（基于内容哈希）
4. 确保 puzzles/ 目录在服务器上有写权限（聊天录入需要）
