// 开发用：打开页面并求值 / 收集控制台错误
import fs from 'node:fs';
const [url, expr, wait = '8000'] = process.argv.slice(2);
const PORT = 9333;
const j = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })).json();
const ws = new WebSocket(j.webSocketDebuggerUrl);
let seq = 0; const pending = new Map(); const logs = [];
ws.addEventListener('message', (ev) => {
  const m = JSON.parse(ev.data);
  if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
  else if (m.method === 'Runtime.consoleAPICalled') logs.push('console: ' + m.params.args.map(a => a.value ?? a.description).join(' '));
  else if (m.method === 'Runtime.exceptionThrown') logs.push('EXC: ' + (m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text));
  else if (m.method === 'Network.loadingFailed') logs.push('NETFAIL: ' + m.params.errorText + ' ' + m.params.type);
  else if (m.method === 'Network.responseReceived' && m.params.response.status >= 400) logs.push('HTTP ' + m.params.response.status + ' ' + m.params.response.url);
});
await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
const send = (method, params = {}) => new Promise((res) => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await send('Runtime.enable'); await send('Network.enable'); await send('Page.enable');
await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false });
await send('Page.navigate', { url });
await sleep(+wait);
const r = await send('Runtime.evaluate', { expression: expr || 'document.body.innerText.slice(0,500)', returnByValue: true, awaitPromise: true });
console.log('EVAL:', JSON.stringify(r.result?.result?.value ?? r.result, null, 1).slice(0, 1800));
logs.forEach(l => console.log('LOG:', l.slice(0, 500)));
ws.close(); process.exit(0);
