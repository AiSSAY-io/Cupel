#!/usr/bin/env node
// Copyright © 2026 AiSSAY, Inc. All rights reserved.
// Use is governed by the LICENSE file that ships with this copy.
//
// cupel_connector.cjs — the half of Cupel's connector that Claude's desktop app starts (20.9.0).
//
// Claude's app speaks MCP to this program over its standard input and output, and ships the Node that runs it, so a
// person installs nothing. This program does one thing: it speaks the protocol. For every tool call it runs
// `cupel_connect.py --call` once, on the Python that runs Cupel, hands it the call as one line of JSON and hands the
// answer back. What a tool does, and every word a tool says, is the Python half's and the welfare layer's.
//
// WHAT IT HOLDS TO
//   - It loads nothing but Node itself: four built-in modules, no package to fetch and none to trust.
//   - It opens no connection to anything. It reads two small notes, starts one helper, and writes to its own output.
//   - It installs nothing. If Cupel has never been started on this computer there is no Python to run the helper on,
//     and it says so in plain words, with the one thing to do (the table's `not_ready`).
//   - The table (`cupel_tools.json`) names every tool once. This file reads it and says nothing of its own about a tool.
//   - It speaks the versions of the protocol that begin with a handshake, and answers "no such method" to everything
//     else. A newer client that first asks `server/discover` takes that answer as a server of the handshake kind and
//     falls back to the handshake: the official clients are run against this file in test_connector_parity.py.
//
// WHICH PYTHON. `Start Cupel` settles which Python runs Cupel and writes it down in one line,
// `~/.aissay/cupel-python` (cupel_start.note_python). That note is read again on every call, so a person who starts
// Cupel after adding this to Claude does not have to restart Claude.
//
// WHICH CUPEL ANSWERS (20.17.0). What Claude's app keeps is a copy, as old as the day the person added it. Each start of
// Cupel writes down where that Cupel is (`~/.aissay/cupel-folder`, cupel_apps.note_folder). Where it is a newer one than
// this copy, its helper answers the call; where it is not, or is not there any more, this copy's own does. So a person who
// gets a newer Cupel and starts it has nothing to add to Claude a second time. What the tools are called, and what they say
// of themselves, stays what is in this copy: that is what Claude showed the person.
'use strict';

const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');

const HERE = __dirname;
// The protocol versions this speaks, newest first. All four begin with `initialize`.
const PROTOCOLS = ['2025-11-25', '2025-06-18', '2025-03-26', '2024-11-05'];
const TABLE = JSON.parse(fs.readFileSync(path.join(HERE, 'cupel_tools.json'), 'utf8'));
const VERSION = fs.readFileSync(path.join(HERE, 'VERSION'), 'utf8').trim();
const WORKER = 'cupel_connect.py';
const MAX_LINE = 4 * 1024 * 1024;        // one message in; the largest thing a tool takes is a 24 KB drawing
const MAX_ANSWER = 16 * 1024 * 1024;     // one answer from the helper
// How long the helper may take. A person's computer can be slow to start a Python; it is never this slow.
const TIMEOUT_MS = Math.max(0.2, Number(process.env.CUPEL_CONNECT_TIMEOUT) || 120) * 1000;

const NAMES = new Set(TABLE.tools.map((t) => t.name));
const TOOLS = TABLE.tools.map((t) => ({
  name: t.name,
  title: t.title,
  description: t.description,
  inputSchema: t.input,
  // Nothing here deletes or overwrites (a report is added to a log), and nothing reaches outside this computer.
  annotations: { title: t.title, readOnlyHint: t.read_only === true, destructiveHint: false, openWorldHint: false },
}));

function log(line) {
  try { process.stderr.write('[cupel] ' + line + '\n'); } catch (e) { /* nowhere to say it */ }
}

function send(message) {
  try { process.stdout.write(JSON.stringify(message) + '\n'); } catch (e) { /* the app has gone */ }
}

// Every character past plain ASCII as \uXXXX: the helper then reads the same text whatever this computer's own
// character set is. (Windows hands a program its input in the system's code page unless told otherwise.)
function ascii(text) {
  return text.replace(/[\u007f-\uffff]/g, (c) => '\\u' + ('000' + c.charCodeAt(0).toString(16)).slice(-4));
}

function aissayHome() {
  return process.env.AISSAY_HOME || path.join(os.homedir(), '.aissay');
}

function cupelPython() {
  try {
    const noted = fs.readFileSync(path.join(aissayHome(), 'cupel-python'), 'utf8').trim();
    if (noted && fs.statSync(noted).isFile()) return noted;
  } catch (e) { /* no note yet, or it names a Python that is no longer there */ }
  return null;
}

function newer(a, b) {
  const [x, y] = [a, b].map((v) => (/^\d{1,6}\.\d{1,6}\.\d{1,6}$/.test(v) ? v.split('.').map(Number) : null));
  if (!x || !y) return false;
  const i = [0, 1, 2].find((n) => x[n] !== y[n]);
  return i !== undefined && x[i] > y[i];
}

// The helper of the newest Cupel on this computer, where that is a newer one than this copy; otherwise this copy's own.
// On a Mac only the note's second line is followed, to the copy of Cupel's part that is kept beside the note. The first
// names Cupel's own folder, which is mostly in Downloads, and a look in there has the Mac ask whether Claude may.
function helper() {
  try {
    const home = aissayHome();
    const [folder, part] = fs.readFileSync(path.join(home, 'cupel-folder'), 'utf8').split(/\r?\n/);
    const at = process.platform !== 'darwin' ? folder : part ? path.join(home, part) : '';
    if (at && newer(fs.readFileSync(path.join(at, 'VERSION'), 'utf8').trim(), VERSION) && fs.statSync(path.join(at, WORKER)).isFile()) return path.join(at, WORKER);
  } catch (e) { /* Cupel has not been started here, or it is not where it was: this copy's own */ }
  return path.join(HERE, WORKER);
}

let client = '';                                            // the program that started this, by the name it gives itself (20.13.0)

// One tool call: one run of the helper. Resolves to { text, isError } whatever happens; it never throws.
function runHelper(tool, args) {
  return new Promise((resolve) => {
    const python = cupelPython();
    if (!python) { resolve({ text: TABLE.not_ready, isError: true }); return; }
    let child;
    try {
      child = spawn(python, [helper(), '--call'], { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    } catch (e) {
      resolve({ text: TABLE.not_ready, isError: true });
      return;
    }
    let out = '';
    let err = '';
    let settled = false;
    const settle = (answer) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(answer);
    };
    const timer = setTimeout(() => {
      log('the helper did not answer in ' + (TIMEOUT_MS / 1000) + ' s and was stopped');
      try { child.kill(); } catch (e) { /* already gone */ }
      settle({ text: TABLE.failed, isError: true });
    }, TIMEOUT_MS);
    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');
    child.stdout.on('data', (d) => { if (out.length < MAX_ANSWER) out += d; });
    child.stderr.on('data', (d) => { err = (err + d).slice(-2000); });
    // the Python the note names could not be run at all: not ready, and Start Cupel puts that right
    child.on('error', () => settle({ text: TABLE.not_ready, isError: true }));
    child.on('close', (code) => {
      let answer = null;
      try { answer = JSON.parse(out.trim().split('\n').pop()); } catch (e) { answer = null; }
      if (answer && answer.ok === true && typeof answer.text === 'string') {
        settle({ text: answer.text, isError: answer.is_error === true });
      } else if (answer && answer.not_ready === true) {
        settle({ text: TABLE.not_ready, isError: true });
      } else {
        // the last line of what it said goes to the app's own log, for whoever is asked to help; never to the chat
        log('the helper ended with code ' + code + ': ' + (err.trim().split('\n').pop() || '(it said nothing)'));
        settle({ text: TABLE.failed, isError: true });
      }
    });
    child.stdin.on('error', () => { /* the helper ended before it read the call; `close` says the rest */ });
    child.stdin.end(ascii(JSON.stringify({ tool: tool, arguments: args, client: client })));
  });
}

// Tool calls run one at a time: two helpers writing the same log at once is a thing nobody needs to reason about.
let calls = Promise.resolve();

function callTool(name, args) {
  const next = calls.then(() => runHelper(name, args));
  calls = next.then(() => undefined, () => undefined);
  return next;
}

const isId = (v) => typeof v === 'string' || (typeof v === 'number' && Number.isFinite(v));
const result = (id, value) => ({ jsonrpc: '2.0', id: id, result: value });
const failure = (id, code, message) => ({ jsonrpc: '2.0', id: id, error: { code: code, message: message } });

// One message in; a response to send, or null when none is owed (a notification, or a reply to nothing we asked).
async function answer(msg) {
  if (msg === null || typeof msg !== 'object' || Array.isArray(msg)) return failure(null, -32600, 'Invalid Request');
  if (typeof msg.method !== 'string') {
    if ('result' in msg || 'error' in msg) return null;
    return failure(isId(msg.id) ? msg.id : null, -32600, 'Invalid Request');
  }
  if (!('id' in msg)) return null;                         // a notification: nothing is owed, whatever it says
  if (!isId(msg.id)) return failure(null, -32600, 'Invalid Request');
  const id = msg.id;
  const params = msg.params !== null && typeof msg.params === 'object' && !Array.isArray(msg.params) ? msg.params : {};
  switch (msg.method) {
    case 'initialize': {
      const asked = typeof params.protocolVersion === 'string' ? params.protocolVersion : '';
      client = params.clientInfo && typeof params.clientInfo.name === 'string' ? params.clientInfo.name.slice(0, 80) : '';
      return result(id, {
        protocolVersion: PROTOCOLS.includes(asked) ? asked : PROTOCOLS[0],
        capabilities: { tools: { listChanged: false } },
        serverInfo: { name: TABLE.server.name, title: TABLE.server.title, version: VERSION },
        instructions: TABLE.instructions,
      });
    }
    case 'ping':
      return result(id, {});
    case 'tools/list':
      return result(id, { tools: TOOLS });
    case 'tools/call': {
      if (typeof params.name !== 'string' || !NAMES.has(params.name)) {
        return failure(id, -32602, 'Unknown tool: ' + String(params.name).slice(0, 80));
      }
      const args = params.arguments === undefined || params.arguments === null ? {} : params.arguments;
      if (typeof args !== 'object' || Array.isArray(args)) {
        return failure(id, -32602, 'The arguments of a tool call are an object.');
      }
      const r = await callTool(params.name, args);
      return result(id, { content: [{ type: 'text', text: r.text }], isError: r.isError });
    }
    default:
      return failure(id, -32601, 'Method not found: ' + msg.method.slice(0, 80));
  }
}

async function onLine(line) {
  let msg;
  try {
    msg = JSON.parse(line);
  } catch (e) {
    send(failure(null, -32700, 'Parse error'));
    return;
  }
  try {
    if (Array.isArray(msg)) {                               // a batch (the 2025-03-26 version of the protocol allows one)
      if (msg.length === 0) { send(failure(null, -32600, 'Invalid Request')); return; }
      const replies = (await Promise.all(msg.map(answer))).filter((r) => r !== null);
      if (replies.length) send(replies);
      return;
    }
    const reply = await answer(msg);
    if (reply !== null) send(reply);
  } catch (e) {
    log('could not answer a message: ' + (e && e.message ? e.message : String(e)));
    send(failure(msg && isId(msg.id) ? msg.id : null, -32603, 'Internal error'));
  }
}

let buffer = '';
let pending = 0;
let ended = false;

function maybeExit() {
  if (ended && pending === 0) process.exit(0);
}

process.stdin.setEncoding('utf8');
process.stdin.on('data', (chunk) => {
  buffer += chunk;
  let at;
  while ((at = buffer.indexOf('\n')) >= 0) {
    const line = buffer.slice(0, at).trim();
    buffer = buffer.slice(at + 1);
    if (!line) continue;
    pending += 1;
    const done = () => { pending -= 1; maybeExit(); };
    onLine(line).then(done, done);
  }
  if (buffer.length > MAX_LINE) {                           // a message with no end: answer once, and start again clean
    buffer = '';
    send(failure(null, -32700, 'Parse error'));
  }
});
process.stdin.on('end', () => { ended = true; maybeExit(); });
process.stdout.on('error', () => process.exit(0));          // the app closed its end: there is nobody to answer
log('connector ' + VERSION + ' ready');
