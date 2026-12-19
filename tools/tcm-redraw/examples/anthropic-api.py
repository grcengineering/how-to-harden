import sys
import yaml
src = lambda t,u: {'title':t+' - Claude Platform docs','date':'Undated, read Dec 2026','by':'Anthropic','url':u}
D='https://platform.claude.com/docs/en/'
spec = {'add_sources': {
 'arch-auth': src('Authentication', D+'manage-claude/authentication'),
 'arch-wif': src('Workload Identity Federation', D+'manage-claude/workload-identity-federation'),
 'arch-workspaces': src('Workspaces', D+'manage-claude/workspaces'),
 'arch-ma-secure': src('Secure your Managed Agents deployment', D+'managed-agents/secure-deployment'),
 'arch-vaults': src('Authenticate with vaults', D+'managed-agents/vaults'),
 'arch-aws': src('Claude Platform on AWS', D+'build-with-claude/claude-platform-on-aws'),
 'arch-cmek': src('Customer-managed encryption keys', D+'manage-claude/cmek'),
 'arch-analytics': src('Usage and Cost Analytics API', D+'manage-claude/usage-cost-analytics-api'),
 'arch-retention': src('API and data retention', D+'manage-claude/api-and-data-retention'),
 'arch-residency': src('Data residency', D+'manage-claude/data-residency'),
 'arch-compliance': src('Compliance API', D+'manage-claude/compliance-api'),
 'arch-rate-limits': src('Rate Limits API', D+'manage-claude/rate-limits-api'),
}}
COLS=[[44,150],[272,156],[478,170],[700,170],[922,170],[1150,150]]
ROWS=[136,232,322,432,522,634]
N = lambda label,sub,kind,zone,col,row,sources=None: dict(label=label,sub=sub,kind=kind,zone=zone,col=col,row=row,**({'sources':sources} if sources else {}))
nodes = {
 'attacker': N('Attacker','Finds and replays keys','actor','Outside your org',0,0),
 'devs': N('Console members','Admins, developers','actor','Your apps and teams',1,0,['arch-workspaces']),
 'app': N('Your app backend','Sends an sk-ant API key','service','Your apps and teams',1,1,['arch-auth']),
 'ci': N('Federated workloads','IdP-signed OIDC JWT','actor','Your apps and teams',1,2,['arch-wif']),
 'kms': N('Your CMEK key',"In your KMS; can't detach",'asset','Your cloud accounts',1,4,['arch-cmek']),
 'aws': N('Claude Platform on AWS','IAM on workspace ARNs','entry','Your cloud accounts',1,3,['arch-aws']),
 'console': N('Claude Console','Members, roles, workspaces','service','Credentials and admin',2,0,['arch-workspaces']),
 'keys': N('Developer API keys','Workspace or org scope','identity','Credentials and admin',2,1,['arch-auth','arch-workspaces']),
 'wif': N('Federation rules','fdrl_ mints sk-ant-oat01','identity','Credentials and admin',2,2,['arch-wif']),
 'siem': N('SIEM, FinOps alerts','CloudTrail, usage, activity','service','Security operations',2,5,['arch-compliance','arch-aws']),
 'limits': N('Spend and rate limits','Per workspace, under org','boundary','API and workspaces',3,0,['arch-rate-limits','arch-workspaces']),
 'msgapi': N('Claude API (/v1)','Messages, Files, Batches','entry','API and workspaces',3,1,['arch-auth','arch-retention']),
 'geo': N('Data residency','Allowed, default inference geo','boundary','API and workspaces',3,2,['arch-residency']),
 'wsdata': N('Workspace resources','Files, Batches, Skills','asset','API and workspaces',3,3,['arch-workspaces','arch-retention']),
 'reports': N('Usage, Activity Feed','Analytics, Compliance API','service','API and workspaces',3,4,['arch-analytics','arch-compliance']),
 'session': N('Agent session','Tools, permission policies','service','Managed Agents',4,1,['arch-ma-secure']),
 'sandbox': N('Cloud environment','Sandbox, allowed_hosts','boundary','Managed Agents',4,2,['arch-ma-secure']),
 'vault': N('Vaults','Secret swapped at egress','boundary','Managed Agents',4,3,['arch-vaults']),
 'page': N("Attacker's web page",'Planted instructions','actor','Services agents call',5,1),
 'mcp': N('MCP servers, APIs','Called with vault secrets','asset','Services agents call',5,3,['arch-ma-secure','arch-vaults']),
}
E = lambda f,t,l,**k: dict({'from':f,'to':t,'label':l},**k)
edges = {
 'devs-console': E('devs','console','signs in'),
 'console-keys': E('console','keys','creates keys'),
 'console-limits': E('console','limits','sets limits'),
 'app-keys': E('app','keys','x-api-key'),
 'ci-wif': E('ci','wif','JWT'),
 'ci-aws': E('ci','aws','SigV4',label_at=[356,388,'start']),
 'keys-msg': E('keys','msgapi','authorizes'),
 'wif-msg': E('wif','msgapi','access token',points=[[648,347],[676,347],[676,269],[700,269]],label_at=[682,312,'start']),
 'msg-limits': E('msgapi','limits','meters'),
 'msg-geo': E('msgapi','geo','checks geo'),
 'geo-ws': E('geo','wsdata','stores'),
 'msg-session': E('msgapi','session','starts',points=[[870,250],[922,250]]),
 'msg-reports': E('msgapi','reports','usage events',points=[[870,271],[892,271],[892,547],[870,547]],label_at=[898,515,'start']),
 'aws-ws': E('aws','wsdata','same /v1 API',points=[[428,449],[700,449]]),
 'ws-kms': E('wsdata','kms','KMS key use',points=[[700,469],[450,469],[450,547],[428,547]],label_at=[520,486,'middle']),
 'reports-siem': E('reports','siem','pulled pages',points=[[785,572],[785,659],[648,659]]),
 'aws-siem': E('aws','siem','CloudTrail events',points=[[272,470],[243,470],[243,659],[478,659]]),
 'session-sandbox': E('session','sandbox','runs tools'),
 'sandbox-vault': E('sandbox','vault','outbound HTTPS'),
 'vault-mcp': E('vault','mcp','injects'),
 'session-page': E('session','page','web_fetch',points=[[1092,250],[1150,250]]),
 'att-app': E('attacker','app','takes a key',drawn=False,points=[[194,161],[219,161],[219,257],[272,257]]),
 'page-session': E('page','session','returns its text',drawn=False,points=[[1150,266],[1092,266]]),
}
Z = lambda x,y,w,h: [x,y,w,h,x+10,y+18]
spec['set'] = {
 'parts_label': 'your Claude Console organization and what calls it',
 'diagram_description': ("Your organization holds your apps and teams, your cloud accounts, your Claude Console organization (hosted by Anthropic) "
   "and security operations. Members create Developer API keys in the Claude Console; your app sends a key with each request, and "
   "federated workloads trade an OIDC token at a federation rule for a short-lived access token. The Claude API checks spend and rate "
   "limits and data residency, then stores Files, Batches and Skills in the workspace, optionally under your own KMS key; Claude Platform "
   "on AWS reaches workspaces through AWS IAM. Managed Agents sessions run tools in a cloud environment, and vaults swap real secrets "
   "into outbound calls to MCP servers and APIs. Usage reports, the Activity Feed and CloudTrail go to your SIEM. Selecting a threat "
   "numbers each step of its attack path and ends at what the attacker gains."),
 'zones': ['Outside your org','Your organization','Your apps and teams','Your cloud accounts','Your Claude Console org',
           'Credentials and admin','API and workspaces','Managed Agents','Security operations','Services agents call'],
 'zone_styles': {'Outside your org':'external','Your organization':'tenant','Your apps and teams':'boundary',
   'Your cloud accounts':'boundary','Your Claude Console org':'vendor','Credentials and admin':'vendor','API and workspaces':'vendor',
   'Managed Agents':'vendor','Security operations':'operations','Services agents call':'external'},
 'layout': {'columns': COLS, 'rows': ROWS, 'node_height': 50, 'size': [1330,736],
   'zones': {
     'Outside your org': Z(30,20,178,700),
     'Your organization': Z(230,20,886,700),
     'Your apps and teams': Z(256,52,184,330),
     'Your cloud accounts': Z(256,394,184,190),
     'Your Claude Console org': Z(462,52,646,534),
     'Credentials and admin': Z(470,84,186,302),
     'API and workspaces': Z(692,84,186,496),
     'Managed Agents': Z(914,196,186,300),
     'Security operations': Z(462,600,240,104),
     'Services agents call': Z(1132,20,184,700)}},
 'nodes': nodes, 'edges': edges}
P = lambda path,steps,label,sub,cell,pts,**k: dict({'path':path,'steps':steps,'outcome':{'label':label,'sub':sub,'cell':cell,'points':pts}},**k)
T1=[[870,240],[898,240],[898,161],[922,161]]
WS=[[720,482],[720,500],[664,500],[664,547],[648,547]]
spec['threats'] = {
 't1': P(['att-app','app-keys','keys-msg'],['Find a key in code or CI','Replay the sk-ant key','Unexpired key is accepted'],
         'Calls as your workspace','Model use, data and spend',[4,0],T1,target='msgapi',marker='keys'),
 't2': P(['att-app','app-keys','keys-msg','msg-geo','geo-ws'],['Take a dev or org-scoped key','Name the prod workspace',
         'Org scope spans workspaces','Prod settings apply','Read prod files, batches'],
         'Prod reached from dev','Data and quota exposed',[2,4],WS,target='wsdata',marker='wsdata'),
 't3': P(['att-app','app-keys','keys-msg','msg-geo','geo-ws'],['Use a leftover key','Call the Files or Batches API',
         'Key is accepted','Geo left on global','Read retained files, batches'],
         'Data outside boundary','Held or run off-limits',[2,4],WS,target='wsdata',marker='geo'),
 't4': P(['page-session','session-sandbox','sandbox-vault','vault-mcp'],['Agent fetches planted text','Tools run with no ask',
         'Call out to an allowed host','Vault secret swapped in'],
         'Agent hijacked','Writes, misuse, data out',[5,4],[[1225,482],[1225,522]],target='mcp',marker='sandbox'),
 't5': P(['att-app','app-keys','keys-msg','msg-limits'],['Steal a key','Flood requests with it','Key is accepted','No cap stops the spend'],
         'Unbudgeted spend','Quota gone for real work',[4,0],[[870,161],[922,161]],target='limits',marker='limits'),
}
spec['controls_at'] = {'1.1':['keys'],'1.2':['keys'],'1.3':['wif'],'2.1':['wsdata'],'2.2':['console'],'2.3':['aws'],
  '3.1':['geo'],'3.2':['wsdata'],'3.3':['kms'],'3.4':['session','vault'],'4.1':['reports'],'4.2':['limits']}
yaml.safe_dump(spec, sys.stdout,sort_keys=False,width=120,allow_unicode=True)
