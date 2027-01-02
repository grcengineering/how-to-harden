// hth-covers: packs/chatgpt-dots/api packs/chatgpt-dots/config packs/chatgpt-enterprise/api packs/chatgpt-work-codex/cli
// hth-covers: packs/chatgpt-work-codex/config
import {test,expect,afterAll} from 'bun:test';
import {mkdtemp,mkdir,writeFile,chmod,readFile,stat,rm,readdir,symlink} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
const root=resolve(import.meta.dir,'..');
const scratch=await mkdtemp(join(tmpdir(),'hth-openai-workspace-'));
afterAll(()=>rm(scratch,{recursive:true,force:true}));
const workspace='11111111-2222-4333-8444-555555555555';
const secret='FAKE_fixture_only_workspace_token';
const envBase={...process.env,HTH_PROFILE_LEVEL:'3',CHATGPT_WORKSPACE_ID:workspace,CHATGPT_ADMIN_KEY:secret,HTH_AFTER:'2026-11-01T00:00:00Z'};
let sequence=0;
async function fixture(){const dir=join(scratch,String(++sequence));await mkdir(join(dir,'bin'),{recursive:true});
const mock=`#!${process.execPath}\nconst args=process.argv.slice(2),input=await Bun.stdin.text();\nawait Bun.write(process.env.MOCK_CALLS,(await Bun.file(process.env.MOCK_CALLS).exists()?await Bun.file(process.env.MOCK_CALLS).text():'')+JSON.stringify({args,input})+'\\n');\nconst out=args[args.indexOf('-o')+1],url=args.find(v=>v.startsWith('https://'));\nlet status='200',body;\nif(url.includes('/workspace_agents/')){body={object:'workspace_agent.trigger_run',id:process.env.HTH_RUN_ID,api_trigger_id:process.env.HTH_TRIGGER_ID,status:'completed',error:null};if(process.env.MOCK_MODE==='wrong-run')body.id='apirun_wrong';}\nelse if(url.endsWith('/logs')){const after=args.find(v=>v.startsWith('after='));body=after==='after=2026-11-01T01:00:00Z'?{data:[{id:'log_c'}],has_more:false,last_end_time:'2026-11-01T02:00:00Z'}:{data:[{id:'log_a'},{id:'log_b'}],has_more:true,last_end_time:'2026-11-01T01:00:00Z'};if(process.env.MOCK_MODE==='bad-page')body={data:{},has_more:false};if(process.env.MOCK_MODE==='stuck')body.last_end_time='2026-11-01T00:00:00Z';}\nelse {body={id:url.split('/').at(-1),client_id:'DOTS',agent:{id:'dot_fixture'}};if(process.env.MOCK_MODE==='partial'&&url.endsWith('/log_b')){status='429';body={error:'rate limited'};}}\nawait Bun.write(out,process.env.MOCK_MODE==='invalid-jsonl'&&!url.endsWith('/logs')?'42\\n{}\\n':JSON.stringify(body)+'\\n');process.stdout.write(status);\n`;
await writeFile(join(dir,'bin','curl'),mock);await chmod(join(dir,'bin','curl'),0o700);
return {dir,env:{...envBase,PATH:join(dir,'bin')+':'+process.env.PATH,MOCK_CALLS:join(dir,'calls.jsonl'),HTH_LOG_DIR:join(dir,'logs')}};}
async function run(file:string,env:any,args:string[]=[]){const p=Bun.spawn(['bash',join(root,file),...args],{env,stdout:'pipe',stderr:'pipe'});const [stdout,stderr,code]=await Promise.all([new Response(p.stdout).text(),new Response(p.stderr).text(),p.exited]);return{stdout,stderr,code};}
const enterprise='packs/chatgpt-enterprise/api/hth-chatgpt-enterprise-6.06-stream-to-siem.sh';
test('Compliance exporter follows pages, commits only complete pages, and protects local evidence',async()=>{const f=await fixture();const r=await run(enterprise,{...f.env,HTH_EVENT_TYPES:'CODEX_LOG'});expect(r.code).toBe(0);expect(await readFile(join(f.env.HTH_LOG_DIR,'CODEX_LOG.checkpoint'),'utf8')).toBe('2026-11-01T02:00:00Z\n');
for(const name of ['log_a','log_b','log_c'])expect((await stat(join(f.env.HTH_LOG_DIR,'CODEX_LOG-'+name+'.jsonl'))).mode&0o777).toBe(0o600);
expect((await stat(f.env.HTH_LOG_DIR)).mode&0o777).toBe(0o700);
const calls=(await readFile(f.env.MOCK_CALLS,'utf8')).trim().split('\n').map(JSON.parse);expect(calls).toHaveLength(5);expect(calls.every(c=>c.args[0]==="-q"&&c.args.includes("--max-filesize"))).toBe(true);expect(calls.every(c=>!c.args.some((v:string)=>v.includes(secret)))).toBe(true);expect(calls.every(c=>c.input.includes(secret))).toBe(true);expect(calls.every(c=>!c.args.includes('--location-trusted'))).toBe(true);expect(r.stdout).not.toContain(secret);});
test('failed download leaves checkpoint unchanged and completed files can resume without duplicate fetch',async()=>{const f=await fixture();let r=await run(enterprise,{...f.env,HTH_EVENT_TYPES:'CODEX_LOG',MOCK_MODE:'partial'});expect(r.code).toBe(2);expect(r.stderr).toContain('HTTP 429');expect(await Bun.file(join(f.env.HTH_LOG_DIR,'CODEX_LOG.checkpoint')).exists()).toBe(false);expect(await Bun.file(join(f.env.HTH_LOG_DIR,'CODEX_LOG-log_a.jsonl')).exists()).toBe(true);
r=await run(enterprise,{...f.env,HTH_EVENT_TYPES:'CODEX_LOG'});expect(r.code).toBe(0);const calls=(await readFile(f.env.MOCK_CALLS,'utf8')).trim().split('\n').map(JSON.parse);expect(calls.filter(c=>c.args.some((v:string)=>v.endsWith('/logs/log_a')))).toHaveLength(1);});
test('malformed page, non-object JSONL and nonadvancing time fail without a checkpoint',async()=>{for(const mode of ['bad-page','invalid-jsonl','stuck']){const f=await fixture();const r=await run(enterprise,{...f.env,HTH_EVENT_TYPES:'CODEX_LOG',MOCK_MODE:mode});expect(r.code).toBe(2);expect(await Bun.file(join(f.env.HTH_LOG_DIR,'CODEX_LOG.checkpoint')).exists()).toBe(false);}});
test('invalid credentials and output symlinks stop before network access',async()=>{const f=await fixture();let r=await run(enterprise,{...f.env,CHATGPT_ADMIN_KEY:secret+'\nheader="x"'});expect(r.code).toBe(2);expect(await Bun.file(f.env.MOCK_CALLS).exists()).toBe(false);await mkdir(join(f.dir,'target'));await symlink(join(f.dir,'target'),f.env.HTH_LOG_DIR);r=await run(enterprise,f.env);expect(r.code).toBe(2);expect(await Bun.file(f.env.MOCK_CALLS).exists()).toBe(false);});
test('Dots defaults to actual CODEX_LOG family without guessing an envelope filter',async()=>{const f=await fixture();const r=await run('packs/chatgpt-dots/api/hth-chatgpt-dots-6.01-pull-dots-compliance-records.sh',f.env);expect(r.code).toBe(0);const calls=(await readFile(f.env.MOCK_CALLS,'utf8')).trim().split('\n').map(JSON.parse);expect(calls.filter(c=>c.args.some((v:string)=>v.endsWith('/logs'))).every(c=>c.args.includes('event_type=CODEX_LOG'))).toBe(true);expect(calls.some(c=>c.args.includes('event_type=DOTS'))).toBe(false);});
test('Workspace Agents GET verifies run identity and does not expose token in argv',async()=>{const f=await fixture(),env={...f.env,AGENT_ACCESS_TOKEN:secret,HTH_TRIGGER_ID:'agtch_fixture',HTH_RUN_ID:'apirun_fixture'};const file='packs/chatgpt-enterprise/api/hth-chatgpt-enterprise-6.08-read-trigger-run.sh';let r=await run(file,env);expect(r.code).toBe(0);expect(JSON.parse(r.stdout).status).toBe('completed');r=await run(file,{...env,MOCK_MODE:'wrong-run'});expect(r.code).toBe(2);expect(r.stdout).toBe('');const calls=(await readFile(f.env.MOCK_CALLS,'utf8')).trim().split('\n').map(JSON.parse);expect(calls.every(c=>!c.args.includes('-X')&&!c.args.join(' ').includes(secret))).toBe(true);});
test('native TOML emitters parse, require approved values and keep independent browser routes disabled',async()=>{const outputs:Record<string,any>={};for(const vendor of ['chatgpt-dots','chatgpt-work-codex']){for(const file of await readdir(join(root,'packs',vendor,'config'))){const r=await run(`packs/${vendor}/config/${file}`,{...process.env,HTH_PROFILE_LEVEL:'3',HTH_CONFIG_BASE_URL:'https://config.example.test/team',HTH_WORKSPACE_ID:workspace,HTH_HOOK_SERVER:'approved',HTH_HOOK_TOOL:'review',HTH_OTEL_ENDPOINT:'https://otel.example.test/v1/logs',HTH_CONFIRM_US_CODEX_RESIDENCY:'yes'});expect(r.code).toBe(0);outputs[file]=Bun.TOML.parse(r.stdout);}}
const browser=outputs['hth-chatgpt-work-codex-2.02-browser-deny.sh'];for(const route of ['browser_use','browser_use_external','browser_use_full_cdp_access','in_app_browser'])expect(browser.features[route]).toBe(false);expect(browser.browser_use.default_origin_policy.access).toBe('deny');
expect(outputs['hth-chatgpt-work-codex-1.01-device-authentication.sh'].allowed_chatgpt_workspaces).toEqual([workspace]);expect(outputs['hth-chatgpt-work-codex-3.03-minimal-telemetry.sh'].otel.tool_result.max_bytes).toBe(0);
const hook=outputs['hth-chatgpt-dots-4.03-managed-mcp-hooks.sh'].hooks.PreToolUse[0].hooks[0];expect(hook.type).toBe('mcp_tool');expect(hook.input.tool_input).toBe('${tool_input}');
expect((await run('packs/chatgpt-work-codex/config/hth-chatgpt-work-codex-3.03-minimal-telemetry.sh',{...process.env,HTH_OTEL_ENDPOINT:urlWithSyntheticUserinfo('https://endpoint.example.invalid/v1/logs')})).code).toBe(2);expect((await run('packs/chatgpt-dots/config/hth-chatgpt-dots-5.01-enforce-residency.sh',{...process.env,HTH_CONFIRM_US_CODEX_RESIDENCY:''})).code).toBe(2);});
test('Codex Security wrapper accepts only dry-run with a trusted external non-symlink config',async()=>{const f=await fixture(),repo=join(f.dir,'repo'),config=join(f.dir,'trusted.toml');await mkdir(repo);await writeFile(config,'# fixture\n');const cli=join(f.dir,'bin','codex-security');await writeFile(cli,'#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$MOCK_SECURITY_CALLS"\n');await chmod(cli,0o700);const env={...f.env,MOCK_SECURITY_CALLS:join(f.dir,'security-calls'),HTH_SCAN_REPO:repo,HTH_SCAN_CONFIG:config};const file='packs/chatgpt-work-codex/cli/hth-chatgpt-work-codex-4.01-security-dry-run.sh';let r=await run(file,env);expect(r.code).toBe(0);expect(await readFile(env.MOCK_SECURITY_CALLS,'utf8')).toContain('--dry-run');await writeFile(join(repo,'untrusted.toml'),'# fixture');await symlink(join(repo,'untrusted.toml'),join(f.dir,'linked.toml'));r=await run(file,{...env,HTH_SCAN_CONFIG:join(f.dir,'linked.toml')});expect(r.code).toBe(2);r=await run(file,{...env,HTH_SCAN_CONFIG:join(repo,'untrusted.toml')});expect(r.code).toBe(2);});

test('native configuration emitters refuse invalid and insufficient profiles before output',async()=>{for(const vendor of ['chatgpt-dots','chatgpt-work-codex'])for(const file of await readdir(join(root,'packs',vendor,'config'))){for(const level of ['0','5','invalid']){const r=await run(`packs/${vendor}/config/${file}`,{...process.env,HTH_PROFILE_LEVEL:level});expect(r.code).toBe(2);expect(r.stdout).toBe('');}const source=await Bun.file(join(root,'packs',vendor,'config',file)).text();if(!source.includes('#   profile: L1')){const r=await run(`packs/${vendor}/config/${file}`,{...process.env,HTH_PROFILE_LEVEL:'1'});expect(r.code).toBe(2);expect(r.stdout).toBe('');}}});

// Pluto reconciliation: local read boundaries must not silently allow writes.
test('Dots local baseline denies credential reads without claiming cloud enforcement',async()=>{
const file='packs/chatgpt-dots/config/hth-chatgpt-dots-3.04-local-read-boundary.sh';
const r=await run(file,{...process.env,HTH_PROFILE_LEVEL:'2'});
expect(r.code).toBe(0); const t=Bun.TOML.parse(r.stdout);
expect(t.allowed_sandbox_modes).toEqual(['read-only']);
expect(t.permissions.filesystem.deny_read).toEqual(['~/.ssh','/**/*.env']);
expect(r.stdout).toContain('Native Windows');
});


function urlWithSyntheticUserinfo(origin: string): string {
  const url = new URL(origin);
  url.username = "fixture-user";
  url.password = "fixture-password";
  return url.href;
}
