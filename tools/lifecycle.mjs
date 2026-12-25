// 开发用：验证「刷新不退出、关页 3 秒退出」的页面生命周期
const [url] = process.argv.slice(2);
const PORT = 9333;
const j = await (await fetch(`http://127.0.0.1:${PORT}/json/new?about:blank`, { method: 'PUT' })).json();
const ws = new WebSocket(j.webSocketDebuggerUrl);
let seq = 0; const pending = new Map();
ws.addEventListener('message', (ev) => { const m = JSON.parse(ev.data); if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } });
await new Promise((res, rej) => { ws.addEventListener('open', res); ws.addEventListener('error', rej); });
const send = (method, params = {}) => new Promise((res) => { const id = ++seq; pending.set(id, res); ws.send(JSON.stringify({ id, method, params })); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
await send('Page.enable'); await send('Runtime.enable');
await send('Page.navigate', { url });
for (let i = 0; i < 20; i++) { await sleep(500); const r = await send('Runtime.evaluate', { expression: '!!(window.__PK__ && document.querySelector("#overviewStamp") && document.querySelector("#overviewStamp").innerText.includes("最近体检"))', returnByValue: true }); if (r.result?.result?.value) break; }
console.log('loaded');
await sleep(2000);
await send('Page.reload');
await sleep(7000);
let alive = false;
try { const r = await fetch(url.split('/?')[0] + '/api/ping', { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-PK-Token': new URL(url).searchParams.get('t') }, body: '{}' }); alive = r.ok; } catch (e) { alive = false; }
console.log('alive_after_reload=' + alive);
await fetch(`http://127.0.0.1:${PORT}/json/close/${j.id}`);
const t0 = Date.now();
let gone = false;
while (Date.now() - t0 < 15000) {
  await sleep(700);
  try { await fetch(url.split('/?')[0] + '/api/ping', { method: 'POST', body: '{}' }); } catch (e) { gone = true; break; }
}
console.log('server_exited_after_close=' + gone + ' in ' + ((Date.now() - t0) / 1000).toFixed(1) + 's');
process.exit(0);
