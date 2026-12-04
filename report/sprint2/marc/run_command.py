"""Capture real command output, exit code and provenance. Developed by: Marc Bteich."""
import argparse
from datetime import datetime
import os
from pathlib import Path
import subprocess
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')


# Developed by: Marc Bteich
def run(name, command, cwd=ROOT, check=True):
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PATH'] = str(ROOT/'.venv/Scripts') + os.pathsep + 'C:/msys64/usr/bin' + os.pathsep + env['PATH']
    started = datetime.now(ZoneInfo('Asia/Beirut')).isoformat()
    output = HERE/'evidence'/f'{name}.txt'
    output.parent.mkdir(parents=True, exist_ok=True)
    process = subprocess.Popen(command, cwd=cwd, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace')
    lines = []
    with output.open('w', encoding='utf-8') as stream:
        stream.write(f'Marc Bteich | started {started}\nCommand: {subprocess.list2cmdline(list(map(str,command)))}\n\n')
        for line in process.stdout:
            stream.write(line)
            stream.flush()
            lines.append(line)
    result = subprocess.CompletedProcess(command, process.wait(), stdout=''.join(lines))
    header = (f'Marc Bteich | started {started}\n'
              f'Working directory: {Path(cwd).relative_to(ROOT) or "."}\n'
              f'Command: {subprocess.list2cmdline(list(map(str,command)))}\nExit code: {result.returncode}\n\n')
    output.write_text(header+result.stdout, encoding='utf-8')
    print(header+result.stdout[-5000:])
    if check and result.returncode:
        raise RuntimeError(f'{name} failed; see {output}')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name')
    parser.add_argument('--cwd', default='.')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command
    if command and command[0] == '--':
        command = command[1:]
    run(args.name, command, ROOT/args.cwd)
