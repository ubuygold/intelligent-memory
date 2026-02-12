#!/usr/bin/env python3
import os
import json
import argparse
import subprocess
from datetime import datetime

WORKSPACE = '/data/workspace'
SCRIPTS = '/data/workspace/skills/intelligent-memory/scripts'


def jprint(obj):
    print(json.dumps(obj, ensure_ascii=False, indent=2))


def run_cmd(cmd, timeout=90):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return {
            'code': p.returncode,
            'stdout': (p.stdout or '').strip(),
            'stderr': (p.stderr or '').strip()
        }
    except subprocess.TimeoutExpired as e:
        return {
            'code': 124,
            'stdout': (e.stdout or '').strip() if e.stdout else '',
            'stderr': f'timeout after {timeout}s'
        }


def action_put(args):
    os.makedirs('/data/workspace/memory', exist_ok=True)
    day = args.date or datetime.utcnow().strftime('%Y-%m-%d')
    path = f'/data/workspace/memory/{day}.md'
    line = f"- [{datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}] {args.text}\n"
    with open(path, 'a', encoding='utf-8') as f:
        f.write(line)
    return {'ok': True, 'action': 'put', 'path': path, 'written': line.strip()}


def action_search(args):
    cmd = ['python3', f'{SCRIPTS}/vector_tool.py', 'search', args.query, f'--top={args.top}', '--json']
    if args.source:
        cmd.append(f'--source={args.source}')
    if args.since_days is not None:
        cmd.append(f'--since_days={args.since_days}')
    res = run_cmd(cmd)
    if res['code'] != 0:
        return {'ok': False, 'action': 'search', 'error': res['stderr'] or res['stdout']}
    try:
        data = json.loads(res['stdout']) if res['stdout'] else []
    except Exception:
        data = res['stdout']
    return {'ok': True, 'action': 'search', 'query': args.query, 'data': data}


def action_update(args):
    cmd = ['python3', f'{SCRIPTS}/distill_memory.py']
    res = run_cmd(cmd)
    return {
        'ok': res['code'] == 0,
        'action': 'update',
        'result': res
    }


def action_decide(args):
    code = f"""
import sys
sys.path.append('/data/workspace/life/projects/decision-logging')
from decision_logger import create_decision
r=create_decision(
 title={args.title!r},
 description={args.description!r},
 decision_type={args.decision_type!r},
 context={args.context!r},
 options={args.options!r},
 selected={args.selected},
 reason={args.reason!r},
 expected_outcome={args.expected!r},
 tags={args.tags!r}
)
print(r['id'])
"""
    res = run_cmd(['python3', '-c', code])
    return {
        'ok': res['code'] == 0,
        'action': 'decide',
        'decisionId': res['stdout'] if res['code'] == 0 else None,
        'result': res
    }


def action_sync(args):
    res = run_cmd(['python3', f'{SCRIPTS}/vector_tool.py', 'index'])
    return {'ok': res['code'] == 0, 'action': 'sync', 'result': res}


def action_validate(args):
    res = run_cmd(['python3', '/data/workspace/life/projects/knowledge-validation/knowledge_validator.py'])
    return {'ok': res['code'] == 0, 'action': 'validate', 'result': res}


def action_guard(args):
    res = run_cmd(['python3', '/data/workspace/life/projects/knowledge-validation/boundary_guard.py'])
    return {'ok': res['code'] == 0, 'action': 'guard', 'result': res}


def action_motivate(args):
    res = run_cmd(['python3', '/data/workspace/life/projects/motivation/motivation_tracker.py'])
    return {'ok': res['code'] == 0, 'action': 'motivate', 'result': res}


def action_pattern(args):
    res = run_cmd(['python3', '/data/workspace/life/projects/pattern-extraction/weekly_pattern_extractor.py'])
    return {'ok': res['code'] == 0, 'action': 'pattern', 'result': res}


def action_optimize(args):
    res = run_cmd(['python3', '/data/workspace/life/projects/nighttime-optimizer/nighttime_optimizer.py'])
    return {'ok': res['code'] == 0, 'action': 'optimize', 'result': res}


def action_health(args):
    checks = {
        'boundary_guard': run_cmd(['python3', '/data/workspace/life/projects/knowledge-validation/boundary_guard.py']),
        'knowledge_validation': run_cmd(['python3', '/data/workspace/life/projects/knowledge-validation/knowledge_validator.py']),
        'pattern_extraction': run_cmd(['python3', '/data/workspace/life/projects/pattern-extraction/weekly_pattern_extractor.py']),
        'nighttime_optimizer': run_cmd(['python3', '/data/workspace/life/projects/nighttime-optimizer/nighttime_optimizer.py']),
        'memory_health_dashboard': run_cmd(['bash', f'{SCRIPTS}/memory-health-dashboard.sh'])
    }
    ok = all(v['code'] == 0 for v in checks.values())
    return {'ok': ok, 'action': 'health', 'checks': checks}


def build_parser():
    p = argparse.ArgumentParser(description='Unified Memory API (store/search/update)')
    sub = p.add_subparsers(dest='cmd', required=True)

    sp = sub.add_parser('put', help='store raw memory line')
    sp.add_argument('--text', required=True)
    sp.add_argument('--date', help='YYYY-MM-DD (UTC), default=today')

    ss = sub.add_parser('search', help='semantic search memory')
    ss.add_argument('--query', required=True)
    ss.add_argument('--top', type=int, default=5)
    ss.add_argument('--source', help='file name filter, e.g. 2026-02-12.md')
    ss.add_argument('--since_days', type=int, help='recent days filter')

    su = sub.add_parser('update', help='run memory distillation update')
    sub.add_parser('sync', help='run vector sync')
    sub.add_parser('validate', help='run knowledge validation')
    sub.add_parser('guard', help='run boundary guard')
    sub.add_parser('motivate', help='run motivation tracker')
    sub.add_parser('pattern', help='run weekly pattern extraction')
    sub.add_parser('optimize', help='run nighttime optimizer')

    sd = sub.add_parser('decide', help='write a decision log')
    sd.add_argument('--title', required=True)
    sd.add_argument('--description', required=True)
    sd.add_argument('--decision_type', default='architecture')
    sd.add_argument('--context', required=True)
    sd.add_argument('--options', nargs='+', required=True)
    sd.add_argument('--selected', type=int, default=0)
    sd.add_argument('--reason', required=True)
    sd.add_argument('--expected', required=True)
    sd.add_argument('--tags', nargs='*', default=[])

    sh = sub.add_parser('health', help='run unified memory health checks')

    return p


def main():
    args = build_parser().parse_args()
    if args.cmd == 'put':
        out = action_put(args)
    elif args.cmd == 'search':
        out = action_search(args)
    elif args.cmd == 'update':
        out = action_update(args)
    elif args.cmd == 'sync':
        out = action_sync(args)
    elif args.cmd == 'validate':
        out = action_validate(args)
    elif args.cmd == 'guard':
        out = action_guard(args)
    elif args.cmd == 'motivate':
        out = action_motivate(args)
    elif args.cmd == 'pattern':
        out = action_pattern(args)
    elif args.cmd == 'optimize':
        out = action_optimize(args)
    elif args.cmd == 'decide':
        out = action_decide(args)
    elif args.cmd == 'health':
        out = action_health(args)
    else:
        out = {'ok': False, 'error': 'unknown command'}
    jprint(out)


if __name__ == '__main__':
    main()
