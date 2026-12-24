import sys
import yaml
src = lambda t,u,by='Asana': {'title':t,'date':'Undated, read Dec 2026','by':by,'url':u}
spec = {'add_sources': {
  'arch-asana-auth': src('Global authentication settings - Asana docs','https://help.asana.com/s/article/global-authentication-settings'),
  'arch-asana-roles': src('Admin and super admin roles in Asana - Asana docs','https://help.asana.com/s/article/admin-and-super-admin-roles-in-asana'),
  'arch-asana-rbac': src('Role-based access control with custom roles - Asana docs','https://help.asana.com/s/article/role-based-access-control-with-custom-roles'),
  'arch-asana-svc': src('Service accounts - Asana docs','https://help.asana.com/s/article/service-accounts'),
  'arch-asana-scim': src('SCIM - Asana docs','https://developers.asana.com/docs/scim'),
  'arch-asana-audit': src('Audit log events - Asana docs','https://developers.asana.com/docs/audit-log-events'),
  'arch-asana-integrations': src('Integrations management - Asana docs','https://help.asana.com/s/article/app-management-and-integrations'),
  'arch-asana-readonly': src('Read-only links - Asana docs','https://help.asana.com/s/article/read-only-links'),
  'arch-asana-mobile': src('Mobile apps security permissions - Asana docs','https://help.asana.com/s/article/mobile-apps-security-permissions'),
  'arch-asana-org-settings': src('Managing organization settings - Asana docs','https://help.asana.com/s/article/managing-organization-settings'),
  'arch-asana-ai-studio': src('AI Studio - Asana docs','https://asana.com/product/ai/ai-studio'),
}}
MCP='vc-developers-asana-com-76a4cf'
N = lambda label,sub,kind,zone,col,row,sources=None: dict(label=label,sub=sub,kind=kind,zone=zone,col=col,row=row,**({'sources':sources} if sources else {}))
O,TP,P,W,A,AC,LK,WD,AX,S=('Outside your org','Third-party apps','Your people','Workforce identity','Your Asana organization',
  'Admin console','Links, API and MCP','Work data','Audit, export, AI','Security operations')
nodes = {
 'actor': N('Departed member','Password or live session','actor',O,0,0),
 'viewer': N('Anyone with the link','No Asana sign-in needed','actor',O,0,2,['arch-asana-readonly']),
 'integrations': N('Integrations','OAuth apps, PAT scripts','actor',TP,0,3,['arch-asana-integrations']),
 'mcpclient': N('MCP clients','Claude, ChatGPT, Cursor','actor',TP,0,4,[MCP]),
 'members': N('Members and admins','Guests sign in by password','actor',P,1,1,['arch-asana-auth','arch-asana-roles']),
 'idp': N('Your SAML IdP','SAML app, SCIM client','identity',W,2,1,['arch-asana-auth','arch-asana-scim']),
 'sso': N('Authentication settings','SAML, 2FA, session timeout','entry',AC,3,0,['arch-asana-auth']),
 'roles': N('Super admin, admin','Custom roles via RBAC','boundary',AC,4,0,['arch-asana-roles','arch-asana-rbac']),
 'admin': N('Security tab settings','SAML, links, mobile data','asset',AC,5,0,['arch-asana-roles','arch-asana-readonly','arch-asana-mobile']),
 'apps': N('Integrations management','Block or require approval','service',AC,3,1,['arch-asana-integrations',MCP]),
 'user': N('Members list','Members, guests, SCIM state','identity',AC,4,1,['arch-asana-scim','arch-asana-roles']),
 'svc': N('Service accounts','Org-level tokens, scoped','service',AC,5,1,['arch-asana-svc']),
 'sharing': N('Read-only links','Public or company-only','entry',LK,3,2,['arch-asana-readonly']),
 'api': N('Asana REST API','OAuth tokens, PATs','entry',LK,3,3,['arch-asana-integrations']),
 'mcp': N('Asana MCP server','mcp.asana.com/v2, OAuth','entry',LK,3,4,[MCP]),
 'project': N('Projects and tasks','Teams, files, comments','asset',WD,4,2,['arch-asana-readonly','arch-asana-scim']),
 'auditapi': N('Audit Log API','Events kept 90 days','service',AX,5,2,['arch-asana-audit']),
 'export': N('Domain export','JSON, Export API','service',AX,5,3,['arch-asana-org-settings','arch-asana-svc']),
 'ai': N('Asana AI, AI Studio','AI steps on project events','service',AX,5,4,['arch-asana-ai-studio','arch-asana-org-settings','arch-asana-rbac']),
 'siem': N('Your SIEM','Pulls audit events','service',S,6,2,['arch-asana-audit','arch-asana-svc']),
}
E = lambda f,t,l,**k: dict({'from':f,'to':t,'label':l},**k)
edges = {
 'members-idp': E('members','idp','signs in'),
 'idp-sso': E('idp','sso','SAML assertion',points=[[624,220],[624,145],[792,145]],label_at=[700,139,'middle']),
 'idp-user': E('idp','user','SCIM /Users',points=[[624,270],[624,302],[1100,302],[1100,270]],label_at=[740,296,'middle']),
 'sso-user': E('sso','user','session',points=[[958,158],[998,158],[998,232],[1038,232]]),
 'sso-roles': E('sso','roles','admin session',points=[[958,140],[1038,140]]),
 'roles-admin': E('roles','admin','changes',points=[[1204,140],[1304,140]]),
 'roles-svc': E('roles','svc','adds',points=[[1204,158],[1254,158],[1254,232],[1304,232]]),
 'user-apps': E('user','apps','requests apps',points=[[1038,258],[958,258]]),
 'user-project': E('user','project','works in'),
 'viewer-sharing': E('viewer','sharing','opens link'),
 'sharing-project': E('sharing','project','shows views',points=[[958,368],[1038,368]]),
 'integrations-api': E('integrations','api','OAuth token'),
 'api-project': E('api','project','reads, writes',points=[[958,485],[990,485],[990,386],[1038,386]]),
 'mcpclient-mcp': E('mcpclient','mcp','OAuth, HTTP'),
 'mcp-project': E('mcp','project','acts as member',points=[[958,625],[1012,625],[1012,404],[1038,404]]),
 'svc-auditapi': E('svc','auditapi','token reads'),
 'auditapi-siem': E('auditapi','siem','audit events'),
 'project-export': E('project','export','exports',points=[[1204,380],[1266,380],[1266,485],[1304,485]]),
 'project-ai': E('project','ai','triggers AI',points=[[1204,400],[1240,400],[1240,625],[1304,625]]),
 'actor-sso': E('actor','sso','signs in around SAML',drawn=False,points=[[210,133],[792,133]]),
}
spec['drop_edges']=[]
spec['set'] = {
 'parts_label': 'your Asana organization and what reaches it',
 'diagram_description': ("Your organization holds your members and admins, your SAML identity provider, your Asana organization (hosted by Asana) "
   "and your SIEM. Members sign in through the identity provider to Asana's authentication settings, which also take SCIM updates to the "
   "members list; super admins change Security tab settings, manage integrations and add service accounts. Projects and tasks are reached "
   "by members, by read-only links that may be public, by third-party integrations through the REST API and by MCP clients through "
   "Asana's MCP server; projects feed exports and Asana AI. A service account token pulls the Audit Log API into your SIEM. Selecting a "
   "threat numbers each step of its attack path and ends at what the attacker gains."),
 'zones': [O,TP,'Your organization',P,W,A,AC,LK,WD,AX,S],
 'zone_styles': {O:'external',TP:'external','Your organization':'tenant',P:'boundary',W:'boundary',A:'vendor',AC:'vendor',
                 LK:'vendor',WD:'vendor',AX:'vendor',S:'operations'},
 'layout': {
   'columns': [[44,166],[290,166],[536,176],[792,166],[1038,166],[1304,166],[1560,150]],
   'rows': [120,220,360,460,600], 'node_height': 50, 'size': [1766,720],
   'zones': {
     O: [30,20,194,680,42,40],
     TP: [38,420,178,248,48,438],
     'Your organization': [252,20,1486,680,264,40],
     P: [276,52,194,250,286,70],
     W: [522,52,204,250,532,70],
     A: [768,52,726,628,780,70],
     AC: [778,84,706,202,788,102],
     LK: [778,320,190,348,788,338],
     WD: [1026,320,190,348,1036,338],
     AX: [1292,320,190,348,1302,338],
     S: [1544,52,182,400,1554,70]}},
 'nodes': nodes, 'edges': edges}
T = lambda path,steps,label,sub,cell,pts: {'path':path,'steps':steps,'outcome':{'label':label,'sub':sub,'cell':cell,'points':pts}}
PJ=([4,3],[[1121,410],[1121,460]])
spec['threats'] = {
 't1': T(['actor-sso','sso-user','user-project'],['Sign in around SAML','Account never deprovisioned','Open projects and tasks'],
        'Projects exposed','All the account can see',*PJ),
 't2': T(['members-idp','idp-sso','sso-roles','roles-admin'],['Former admin signs in','SAML lets them in','Admin role never removed','Weaken org security settings'],
        'Org security weakened','Settings for the whole org',[6,0],[[1470,145],[1560,145]]),
 't3': T(['viewer-sharing','sharing-project'],['Open a public read-only link','Read list, board, timeline'],
        'Data outside the org','Project data left your org',*PJ),
 't4': {**T(['mcpclient-mcp','mcp-project'],["Connect with member's OAuth",'Act with full member access'],
        'Off-purpose access','Project data read or changed',*PJ),'marker':'mcp'},
}
spec['controls_at'] = {'3.2':['export'],'3.3':['admin'],'3.4':['ai'],'4.1':['auditapi'],'2.7':['svc']}
yaml.safe_dump(spec, sys.stdout,sort_keys=False,width=120,allow_unicode=True)
