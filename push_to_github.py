# -*- coding: utf-8 -*-
"""一键把 final_project 推到 GitHub 空仓库。

用法：
  python push_to_github.py --repo https://github.com/<user>/<repo> --token ghp_xxx \
      [--name "团队名"] [--email team@example.com] [--message "feat: 期末项目首次提交"]

注意：api.github.com 在部分网络下不可达，因此本脚本只用 git（走 github.com）推送；
邀请 collaborator 请在网页 Settings → Collaborators 操作。
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmd, check=True, mask=None):
    show = ' '.join(cmd)
    if mask:
        show = show.replace(mask, '***')
    print('>>> ' + show, flush=True)
    p = subprocess.run(cmd, cwd=HERE, text=True, encoding='utf-8', errors='replace')
    if check and p.returncode != 0:
        sys.exit(f'命令失败：{show}')
    return p


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repo', required=True)
    ap.add_argument('--token', required=True)
    ap.add_argument('--name', default='Final Project Team')
    ap.add_argument('--email', default='team@example.com')
    ap.add_argument('--message', default='feat: 期末项目首次提交')
    args = ap.parse_args()

    repo = args.repo.rstrip('/')
    if repo.endswith('.git'):
        repo = repo[:-4]
    if not repo.startswith('https://github.com/'):
        sys.exit('仓库地址应形如 https://github.com/用户名/仓库名')
    slug = repo[len('https://github.com/'):]
    auth_url = f'https://x-access-token:{args.token}@github.com/{slug}.git'

    if not os.path.isdir(os.path.join(HERE, '.git')):
        run(['git', 'init', '-b', 'main'])
    run(['git', 'config', 'user.name', args.name], check=False)
    run(['git', 'config', 'user.email', args.email], check=False)
    run(['git', 'add', '.'])
    p = run(['git', 'diff', '--cached', '--quiet'], check=False)
    if p.returncode != 0:
        run(['git', 'commit', '-m', args.message])
    else:
        print('没有新的改动需要提交。')

    r = run(['git', 'remote', 'get-url', 'origin'], check=False)
    if r.returncode == 0:
        run(['git', 'remote', 'set-url', 'origin', auth_url])
    else:
        run(['git', 'remote', 'add', 'origin', auth_url])

    run(['git', 'push', '-u', 'origin', 'main'], mask=args.token)
    print('[ok] 推送完成：' + repo)
    print('[next] 到仓库 Settings -> Collaborators 添加 5 位成员。')


if __name__ == '__main__':
    main()
