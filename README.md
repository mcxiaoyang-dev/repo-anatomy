# repo-anatomy

一条命令看清一个 Git 仓库的「健康度」：**历史里最大的文件、占空间的目录、三个月没动的分支、忘了加进 .gitignore 的大块头**。

零依赖（标准库 + 本机 git），输出是纯文本，直接贴 issue。

## 它解决什么

- 仓库 clone 越来越慢，但 `du -sh` 只能告诉你 `.git` 很大，不能告诉你是哪个文件、在哪次提交里进来的。
- 分支列表一长串，谁也说不清哪些是三个月前的实验分支、哪些已经合并可以删。
- 本地工作区里躺着一个 800MB 的 `dataset.zip`，忘了写进 `.gitignore`，某天一个 `git add .` 就永久留在了历史里。

## 特性

- **历史大对象排行**：`rev-list --objects --all` + `cat-file --batch-check` 一次性算出所有 blob 的真实大小，避开「按文件名猜大小」的坑。
- **按天量化分支年龄**：直接给出「多少天前最后一次提交」「是否已合并到 HEAD」，删分支时心里有数。
- **未跟踪大文件**：把 `git status` 里的 `??` 文件按体积排序，提前拦住误提交。
- **零写入**：只读命令，不改分支、不 gc、不动 index。

## 用法

```bash
python repo_anatomy.py
python repo_anatomy.py ../some-repo --top 15
python repo_anatomy.py --stale-days 30
```

输出示例：

```text
仓库：D:\code\demo
概况
----
当前分支：main
工作区：有未提交改动
跟踪文件：412 个
.git 目录：88.4 MB

历史大对象 Top 10
----------------
  62.1 MB  assets/demo.mp4
  11.8 MB  assets/logo.psd
  ...

分支
----
共 9 个分支，其中 4 个超过 90 天没提交
   212 天前  2026-05-14  feature/old-idea  (已合并, mcxiaoyang)
```

## 参数

| 参数 | 说明 |
| --- | --- |
| `path` | 仓库内任意路径，默认 `.` |
| `--top N` | 每组列出前 N 条，默认 10 |
| `--stale-days N` | 多少天没提交算陈旧分支，默认 90 |

## 边界与取舍

- **大仓库会慢**：`--all` 要遍历全部历史，几万个提交的仓库可能要几十秒。
- **只统计 blob**：tree、commit 对象不列，它们不是空间大户。
- **不做清理建议**：要真正瘦身得用 `git filter-repo` / BFG，那会重写历史，属于不可逆操作，本工具只负责把问题摆出来。
- **分支年龄看提交时间**，不是创建时间——Git 本身不记录分支创建时间。

## License

MIT
