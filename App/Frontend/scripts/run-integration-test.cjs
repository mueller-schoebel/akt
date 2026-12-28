#!/usr/bin/env node
const { spawnSync } = require('child_process');
const path = require('path');

function run(cmd, args, opts) {
    const res = spawnSync(cmd, args, { stdio: 'inherit', shell: false, ...opts });
    process.exitCode = res.status === null ? 1 : res.status;
    return res.status;
}

// scripts is in App/Frontend/scripts; Backend is at App/Backend -> go up two levels
const backendDir = path.resolve(__dirname, '..', '..', 'Backend');

const python = process.platform === 'win32' ? 'python' : 'python3';
const args = [path.join('scripts', 'run_tests.py'), '--quick'];
process.stdout.write(`Running backend integration tests (${python})\n`);
run(python, args, { cwd: backendDir, shell: true });
