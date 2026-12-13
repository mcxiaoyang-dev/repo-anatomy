#!/usr/bin/env python3
"""repo-anatomy —— Git 仓库体检：体积大户、历史大文件、陈旧分支、未跟踪大文件。

  python repo_anatomy.py                  # 体检当前目录
  python repo_anatomy.py ../some-repo --top 15

零依赖，只用标准库 + 本机 git。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone


def fix_stdout() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass


def human(size: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024
    return f"{size:.0f} B"


def git(repo: str, *args: str, stdin: str | None = None) -> str:
    try:
        completed = subprocess.run(
            ["git", "-C", repo, *args],
            capture_output=True, text=True, errors="replace", input=stdin,
        )
    except FileNotFoundError:
        raise SystemExit("找不到 git，请先安装 Git 并加入 PATH。")
    if completed.returncode != 0 and not completed.stdout:
        return ""
    return completed.stdout


def dir_size(path: str) -> int:
    total = 0
    for base, _dirs, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(base, name))
            except OSError:
                continue
    return total


def section(title: str) -> None:
    print()
    print(title)
    print("-" * max(12, len(title)))


def blob_sizes(repo: str) -> dict[str, tuple[int, str]]:
    listing = git(repo, "rev-list", "--objects", "--all")
    if not listing:
        return {}
    paths: dict[str, str] = {}
    for line in listing.splitlines():
        parts = line.split(" ", 1)
        if len(parts) == 2:
            paths[parts[0]] = parts[1]
    shas = "".join(f"{sha}\n" for sha in paths)
    checked = git(repo, "cat-file", "--batch-check=%(objecttype) %(objectname) %(objectsize)", stdin=shas)
    blobs: dict[str, tuple[int, str]] = {}
    for line in checked.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == "blob":
            try:
                blobs[parts[1]] = (int(parts[2]), paths.get(parts[1], "(无名对象)"))
            except ValueError:
                continue
    return blobs


def main() -> int:
    fix_stdout()
    parser = argparse.ArgumentParser(description="Git 仓库体检报告")
    parser.add_argument("path", nargs="?", default=".", help="仓库内任意路径，默认当前目录")
    parser.add_argument("--top", type=int, default=10, help="每组列出前 N 条，默认 10")
    parser.add_argument("--stale-days", type=int, default=90, help="超过多少天没提交算陈旧分支，默认 90")
    args = parser.parse_args()

    root = git(args.path, "rev-parse", "--show-toplevel").strip()
    if not root:
        print(f"{args.path} 不是 Git 仓库。")
        return 2

    print(f"仓库：{root}")
    branch = git(root, "rev-parse", "--abbrev-ref", "HEAD").strip()
    dirty = bool(git(root, "status", "--porcelain").strip())
    tracked = len([line for line in git(root, "ls-files").splitlines() if line])
    git_dir = os.path.join(root, ".git")
    git_size = dir_size(git_dir) if os.path.isdir(git_dir) else 0

    section("概况")
    print(f"当前分支：{branch}")
    print(f"工作区：{'有未提交改动' if dirty else '干净'}")
    print(f"跟踪文件：{tracked} 个")
    print(f".git 目录：{human(git_size)}")

    section(f"历史大对象 Top {args.top}")
    blobs = blob_sizes(root)
    ranked = sorted(blobs.values(), reverse=True)[: args.top]
    if not ranked:
        print("没有历史对象（空仓库？）")
    for size, path in ranked:
        print(f"{human(size):>10}  {path}")

    section("分支")
    refs = git(root, "for-each-ref", "--sort=-committerdate",
               "--format=%(refname:short)|%(committerdate:short)|%(committerdate:unix)|%(authorname)",
               "refs/heads", "refs/remotes")
    now = datetime.now(timezone.utc).timestamp()
    rows = []
    for line in refs.splitlines():
        parts = line.split("|")
        if len(parts) < 4 or parts[0].endswith("/HEAD"):
            continue
        try:
            age = (now - int(parts[2])) / 86400
        except ValueError:
            continue
        rows.append((age, parts[0], parts[1], parts[3]))
    merged = {name.strip() for name in git(root, "branch", "--merged", "HEAD", "--format=%(refname:short)").splitlines()}
    stale = [row for row in rows if row[0] > args.stale_days]
    print(f"共 {len(rows)} 个分支，其中 {len(stale)} 个超过 {args.stale_days} 天没提交")
    for age, name, date, author in stale[: args.top]:
        flag = "已合并" if name in merged else "未合并"
        print(f"  {int(age):>4} 天前  {date}  {name}  ({flag}, {author})")

    section(f"未跟踪大文件 Top {args.top}")
    untracked = []
    for line in git(root, "status", "--porcelain", "-uall").splitlines():
        if not line.startswith("?? "):
            continue
        path = line[3:].strip().strip('"')
        full = os.path.join(root, path)
        try:
            if os.path.isfile(full):
                untracked.append((os.path.getsize(full), path))
        except OSError:
            continue
    untracked.sort(reverse=True)
    if not untracked:
        print("没有未跟踪文件。")
    for size, path in untracked[: args.top]:
        print(f"{human(size):>10}  {path}")

    section("最近提交")
    for line in git(root, "log", "-5", "--pretty=%ad  %an  %s", "--date=short").splitlines():
        print(line)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
