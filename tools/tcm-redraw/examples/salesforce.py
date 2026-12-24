import sys
import yaml
src = lambda t,u,by='Salesforce': {'title':t,'date':'Undated, read Dec 2026','by':by,'url':u}
spec = {'add_sources': {
  'sf-login-restrict': src('Restrict Where and When Users Can Log In to Salesforce - Salesforce Security Guide','https://developer.salesforce.com/docs/atlas.en-us.230.0.securityImplGuide.meta/securityImplGuide/admin_loginrestrict.htm'),
  'sf-eca': src('Secure Your Connected Apps and External Client Apps - ISVforce Guide','https://developer.salesforce.com/docs/platform/isvforce/guide/secure-code-ac-eca.html'),
  'sf-event-monitoring': src("An Architect's Guide to Event Monitoring",'https://www.salesforce.com/blog/architect-guide-event-monitoring/'),
  'sf-shield': src('Get to Know Shield Platform Encryption - Trailhead','https://trailhead.salesforce.com/content/learn/modules/shield-platform-encryption-quick-look2/get-to-know-shield-platform-encryption2'),
  'sf-bulk-api': src('Introduction to Bulk API 2.0 and Bulk API - Salesforce Developers','https://developer.salesforce.com/docs/atlas.en-us.api_asynch.meta/api_asynch/asynch_api_intro.htm'),
}}
N = lambda label,sub,kind,zone,col,row,sources=None: dict(label=label,sub=sub,kind=kind,zone=zone,col=col,row=row,**({'sources':sources} if sources else {}))
nodes = {
 'attacker': N('Attacker','Phishes, vishes, steals tokens','actor','Outside your org',0,0),
 'vendor': N('Vendor platform','Drift, Gainsight, HubSpot','actor','Integration vendors',0,3,['drift','gainsight']),
 'tokens': N('Stored OAuth tokens','Refresh tokens the vendor holds','asset','Integration vendors',0,4,['sf-eca','drift']),
 'users': N('Users and admins','Sign in from browsers','actor','Your people',1,0,['sf-login-restrict']),
 'login': N('My Domain login','Login hours, IP ranges','entry','Login and identity',2,0,['sf-login-restrict']),
 'identity': N('Users, profiles','Permission sets, MFA','service','Login and identity',3,0,['sf-login-restrict']),
 'consent': N('OAuth authorization','Users approve apps','entry','Connected apps',2,1,['salesforce-car','sf-eca']),
 'apps': N('Connected apps, ECAs','Scopes, refresh token policy','service','Connected apps',3,1,['sf-eca','salesforce-car']),
 'api': N('REST, Bulk API 2.0','SOQL queries, bulk jobs','entry','Data and APIs',2,3,['sf-bulk-api','sf-event-monitoring']),
 'crm': N('CRM records','Accounts, contacts, cases','asset','Data and APIs',3,3,['sf-bulk-api']),
 'sensitive': N('Encrypted fields','Tenant secret, derived keys','asset','Shield encryption',3,4,['sf-shield']),
 'logs': N('Event Monitoring','Event Log Files, real-time','service','Event Monitoring',4,3,['sf-event-monitoring']),
 'siem': N('SIEM and alerts','Pub/Sub API, connectors','service','Security operations',5,3,['sf-event-monitoring']),
}
E = lambda f,t,l,**k: dict({'from':f,'to':t,'label':l},**k)
edges = {
 'attacker-users': E('attacker','users','vishing'),
 'attacker-vendor': E('attacker','vendor','breaches'),
 'users-login': E('users','login','signs in',points=[[426,141],[500,141]]),
 'users-consent': E('users','consent','approves apps',points=[[426,153],[460,153],[460,247],[500,247]],label_at=[454,198,'end']),
 'vendor-api': E('vendor','api','OAuth token',points=[[214,432],[500,432]],label_at=[440,425,'middle']),
 'vendor-tokens': E('vendor','tokens','stores'),
 'login-identity': E('login','identity','session'),
 'consent-apps': E('consent','apps','grants'),
 'apps-api': E('apps','api','authorizes client',points=[[803,272],[803,325],[578,325],[578,394]],label_at=[584,357,'start']),
 'api-crm': E('api','crm','queries'),
 'crm-sensitive': E('crm','sensitive','contains',label_at=[797,478,'end']),
 'crm-logs': E('crm','logs','events'),
 'logs-siem': E('logs','siem','exports'),
 'identity-apps': E('identity','apps','installs, approves',drawn=False),
 'attacker-login': E('attacker','login','signs in off-hours',drawn=False,points=[[190,166],[190,184],[470,184],[470,155],[500,155]]),
 'tokens-api': E('tokens','api','refreshes',drawn=False,points=[[214,517],[560,517],[560,444]]),
 'api-apps': E('api','apps','uses app grant',drawn=False),
 'apps-crm': E('apps','crm','reads',drawn=False,points=[[830,272],[830,394]]),
 'attacker-api': E('attacker','api','rogue client',drawn=False,points=[[214,153],[240,153],[240,406],[500,406]]),
 'attacker-sensitive': E('attacker','sensitive','raw storage',drawn=False,points=[[214,159],[240,159],[240,537],[718,537]]),
}
spec['drop_edges']=[]
spec['set'] = {
 'parts_label': 'your Salesforce org and what reaches it',
 'diagram_description': ("Your organization holds your users and admins, your Salesforce org (hosted by Salesforce) and security operations. "
   "Users sign in through My Domain login, where login hours and IP ranges apply, and approve apps at OAuth authorization, which "
   "grants connected apps and External Client Apps their scopes and refresh tokens. Integration vendors hold OAuth tokens and call "
   "the REST and Bulk APIs, which query CRM records; sensitive fields are encrypted at rest with Shield Platform Encryption. Event "
   "Monitoring records API, login and export events and sends them to your SIEM. Selecting a threat numbers each step of its "
   "attack path and ends at what the attacker gains."),
 'zones': ['Outside your org','Integration vendors','Your organization','Your people','Your Salesforce org','Login and identity',
           'Connected apps','Data and APIs','Shield encryption','Event Monitoring','Security operations'],
 'zone_styles': {'Outside your org':'external','Integration vendors':'external','Your organization':'tenant','Your people':'boundary',
   'Your Salesforce org':'vendor','Login and identity':'vendor','Connected apps':'vendor','Data and APIs':'vendor',
   'Shield encryption':'boundary','Event Monitoring':'vendor','Security operations':'operations'},
 'layout': {
   'columns': [[44,170],[276,150],[500,156],[718,170],[950,156],[1172,130]],
   'rows': [116,222,300,394,500], 'node_height': 50, 'size': [1340,616],
   'zones': {
     'Outside your org': [30,20,200,576,42,40],
     'Integration vendors': [38,362,184,208,48,380],
     'Your organization': [252,20,1074,576,264,40],
     'Your people': [262,52,174,124,272,70],
     'Your Salesforce org': [482,52,646,532,494,70],
     'Login and identity': [490,84,408,94,500,102],
     'Connected apps': [490,190,408,94,500,208],
     'Data and APIs': [490,362,408,210,500,380],
     'Shield encryption': [600,464,298,96,610,482],
     'Event Monitoring': [940,362,176,94,950,380],
     'Security operations': [1158,52,158,532,1168,70]}},
 'nodes': nodes, 'edges': edges}
P = lambda path,steps,label,sub,cell,pts: {'path':path,'steps':steps,'outcome':{'label':label,'sub':sub,'cell':cell,'points':pts}}
spec['threats'] = {
 't1': P(['attacker-users','users-login','login-identity'],['Phish or replay a password','Sign in at My Domain','Get the user\'s session'],'Account taken over','Everything that user can see',[4,0],[[888,141],[950,141]]),
 't2': P(['attacker-users','users-login','login-identity','identity-apps'],['Phish an admin','Sign in at My Domain','Get an admin session','Approve new apps'],'Whole org exported','Controls switched off',[4,1],[[888,247],[950,247]]),
 't3': P(['attacker-login','login-identity'],['Sign in off-hours','Session outside hours'],'Longer dwell time','Before anyone notices',[4,0],[[888,141],[950,141]]),
 't4': P(['attacker-users','users-consent','consent-apps'],['Vish a user','User approves the app',"App gets the user's reach"],'Bulk export, extortion','As ShinyHunters did in 2025',[4,1],[[888,247],[950,247]]),
 't5': P(['attacker-vendor','vendor-api','api-crm'],['Breach the vendor','Replay its OAuth token','Query CRM records'],'Data stolen at scale','Across many orgs at once',[4,2],[[888,402],[920,402],[920,325],[950,325]]),
 't6': P(['attacker-vendor','vendor-tokens','tokens-api','api-crm'],['Breach the vendor','Take refresh tokens','Refresh, then call API','Query CRM records'],'Access persists','Tokens that never expire',[4,2],[[888,402],[920,402],[920,325],[950,325]]),
 't7': P(['attacker-vendor','vendor-api','api-apps','apps-crm'],['Breach the vendor','Replay its OAuth token','Token carries full scope','Read nearly every object'],'Near-total exposure','From one integration',[4,2],[[888,402],[920,402],[920,325],[950,325]]),
 't8': P(['attacker-api','api-crm','crm-sensitive'],['Use a rogue API client','Bulk-export whole objects','Sensitive fields included'],'Customer data breach','Notices and extortion',[4,4],[[888,525],[950,525]]),
 't9': P(['attacker-sensitive'],['Read raw storage or backups'],'Regulated data exposed','PII, card, health data',[4,4],[[888,525],[950,525]]),
}
yaml.safe_dump(spec, sys.stdout,sort_keys=False,width=120,allow_unicode=True)
