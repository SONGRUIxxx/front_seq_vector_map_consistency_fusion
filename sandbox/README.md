# sandbox —— 个人草稿区

放一次性脚本、notebook、试错的图、还没想清楚的代码。

**这里的内容不进 git。** 每个人的子目录里有一个 `.gitignore`，把里面所有东西都忽略了——所以你在这怎么乱写都行，`git status` 不会看到。

```
sandbox/
├── song/     SONGRUIxxx 的草稿
└── yu/       组员的草稿
```

## 规矩只有一条

**`src/` 里的代码不许 import `sandbox/` 里的东西。**

觉得某个草稿值得留下，就把整理好的版本挪进 `src/`（按职责放），草稿本身扔掉或留着都行。

## 如果想分享一个草稿

临时加一下就行（不加 `-f` 是不会进去的）：

```bash
git add -f sandbox/song/某个实验.py
```

用完记得 `git rm --cached` 撤掉，别让它一直躺在 main 里。
