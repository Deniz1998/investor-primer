// Dependency-free smoke test using a disposable local Chrome debugging session.
// Run only against the localhost panel; no research or cloud spending is triggered.
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';

const project=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
let matches;
for(let i=0;i<50;i++) {
  const logfile=path.join(project,'panel-state','server.log');
  const log=fs.existsSync(logfile)?fs.readFileSync(logfile,'utf8'):'';
  matches=log.match(/http:\/\/127\.0\.0\.1:\d+\/#token=[A-Za-z0-9_-]+/g);
  if(matches?.length)break;
  await new Promise(resolve=>setTimeout(resolve,100));
}
if(!matches?.length) throw new Error('Start the panel and retain its launch URL in panel-state/server.log first.');
const url=matches.at(-1);
const profile=fs.mkdtempSync(path.join(os.tmpdir(),'primer-browser-'));
const chrome=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',[
  '--headless=new','--remote-debugging-port=0','--user-data-dir='+profile,
  '--no-first-run','--no-default-browser-check','about:blank'
],{stdio:'ignore'});
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let ws;
try {
  const portFile=path.join(profile,'DevToolsActivePort');
  for(let i=0;i<100&&!fs.existsSync(portFile);i++) await wait(100);
  const port=fs.readFileSync(portFile,'utf8').split('\n')[0];
  const targets=await (await fetch('http://127.0.0.1:'+port+'/json')).json();
  ws=new WebSocket(targets.find(t=>t.type==='page').webSocketDebuggerUrl);
  await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
  let sequence=0;const pending=new Map(),errors=[];
  ws.onmessage=event=>{
    const message=JSON.parse(event.data);
    if(message.id&&pending.has(message.id)) {
      const {resolve,reject}=pending.get(message.id);pending.delete(message.id);
      message.error?reject(new Error(JSON.stringify(message.error))):resolve(message.result);
    }
    if(message.method==='Runtime.exceptionThrown') errors.push(message.params.exceptionDetails.text);
  };
  function call(method,params={}) {
    return new Promise((resolve,reject)=>{
      const id=++sequence;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}));
      setTimeout(()=>{if(pending.has(id)){pending.delete(id);reject(new Error('Browser command timed out: '+method));}},12000).unref();
    });
  }
  async function evaluate(expression) {
    const result=await call('Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
    if(result.exceptionDetails) throw new Error(result.exceptionDetails.text);
    return result.result.value;
  }
  await call('Runtime.enable');await call('Page.enable');
  await call('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false});
  await call('Page.navigate',{url});
  for(let i=0;i<100;i++){if(await evaluate('!!document.querySelector(".stats")'))break;await wait(100);}
  const reports=[];
  for(const tab of ['overview','research','sources','evidence','decisions','runs','evaluation','operations']) {
    await evaluate(`document.querySelector('[data-tab="${tab}"]').click()`);
    await wait(250);
    const check=await evaluate(`({title:document.getElementById('title').textContent,content:document.getElementById('content').innerText.length,errors:document.querySelectorAll('.notice.error').length})`);
    if(check.content<20||check.errors)throw new Error('Failed tab '+tab+': '+JSON.stringify(check));
    reports.push({tab,...check});
  }
  await evaluate(`document.querySelector('[data-tab="sources"]').click(); document.getElementById('source-search').value='openai'; document.getElementById('source-search').dispatchEvent(new Event('input',{bubbles:true}));`);
  const filtered=await evaluate('document.querySelectorAll("#source-table tbody tr").length');
  if(filtered<1||filtered>30)throw new Error('Source filter did not narrow OpenAI evidence: '+filtered);
  await evaluate(`document.querySelector('[data-tab="overview"]').click();document.querySelector('[data-claim]').click();`);
  if(!await evaluate('!!document.querySelector("#evidence-list details[open]")'))throw new Error('Citation drill-down did not open evidence');
  await evaluate(`document.querySelector('[data-tab="overview"]').click()`);
  const screenshot=await call('Page.captureScreenshot',{format:'png',captureBeyondViewport:false});
  fs.writeFileSync(path.join(project,'panel-state','panel-desktop.png'),Buffer.from(screenshot.data,'base64'));
  await call('Emulation.setDeviceMetricsOverride',{width:390,height:844,deviceScaleFactor:1,mobile:true});
  await wait(200);
  const mobile=await evaluate('({width:innerWidth,scroll:document.documentElement.scrollWidth})');
  if(mobile.scroll>mobile.width+4)throw new Error('Mobile horizontal overflow '+JSON.stringify(mobile));
  if(errors.length)throw new Error('Browser exceptions: '+JSON.stringify(errors));
  const result={passed:true,tabs:reports,source_filter_rows:filtered,citation_drilldown:true,mobile,js_errors:errors,paid_actions_triggered:0};
  fs.writeFileSync(path.join(project,'panel-state','browser-smoke.json'),JSON.stringify(result,null,2));
  console.log(JSON.stringify(result,null,2));
} finally {
  if(ws)ws.close();chrome.kill('SIGTERM');await wait(500);fs.rmSync(profile,{recursive:true,force:true});
}