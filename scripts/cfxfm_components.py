"""
CFXFM project component registry — static data, no Jira API call needed.

Fetched: 2026-04-13  (272 components)

To refresh if components change:
    python cfxfm_components.py --refresh

Usage from other scripts:
    from cfxfm_components import find, by_id, by_name, all_components, COMPONENTS_FETCHED
"""

import sys
import os

COMPONENTS_FETCHED = "2026-04-13"

# ── Static component list ─────────────────────────────────────────────────────
# Format: {"id": "<jira_id>", "name": "<component name>", "lead": "<lead name>"}

COMPONENTS = [
  {"id": "201243", "name": "4G-Platform", "lead": "Karthikeyan V U (Nokia)"},
  {"id": "302858", "name": "4LS_SPECIAL_SUPPORT", "lead": "Csaba Horvath (Nokia)"},
  {"id": "223364", "name": "AcvTool", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201408", "name": "BASE - 3rdParty", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201329", "name": "BASE - CERTMGMT", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201311", "name": "BASE - CMRepo", "lead": "Roopa HS (Nokia)"},
  {"id": "201385", "name": "BASE - CMRepo Customizing", "lead": "Roopa HS (Nokia)"},
  {"id": "200376", "name": "BASE - HP HW", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201387", "name": "BASE - InLab Load balancer", "lead": "K, Pooja 1. (Nokia - IN/Bangalore) [X]"},
  {"id": "201233", "name": "BASE - Inum", "lead": ""},
  {"id": "201389", "name": "BASE - MW FT", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201495", "name": "BASE - MW LOGCOLLECTOR", "lead": "Anil Hatte (Nokia)"},
  {"id": "201292", "name": "BASE - MW ONLINECOUNTER", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201219", "name": "BASE - Middleware", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "200377", "name": "BASE - NSN ATCA HW", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201331", "name": "BASE - NSN Esymac", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201213", "name": "BASE - OAM Agents", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201290", "name": "BASE - OEM SECURITY", "lead": "Anil Hatte (Nokia)"},
  {"id": "201499", "name": "BASE - OEM TIAMs", "lead": "Anil Hatte (Nokia)"},
  {"id": "201402", "name": "BASE - Postgre SQL", "lead": "Anil Hatte (Nokia)"},
  {"id": "201205", "name": "BASE - RHEL", "lead": "K, Pooja 1. (Nokia - IN/Bangalore) [X]"},
  {"id": "201206", "name": "BASE - RHEL OS", "lead": "Anil Hatte (Nokia)"},
  {"id": "201403", "name": "BASE - Redis DB", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201502", "name": "BASE - SWRepo", "lead": "Anil Hatte (Nokia)"},
  {"id": "201391", "name": "BASE - TELESYS", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201217", "name": "BASE - TSP GUI", "lead": "Jha, Vibhuti (Nokia - IN/Bangalore) [X]"},
  {"id": "201392", "name": "BASE - ULTICOM", "lead": "Panda, Sagar (Nokia - IN/Bangalore) [X]"},
  {"id": "201393", "name": "BASE - ULTICOM-OMNI", "lead": "Panda, Sagar (Nokia - IN/Bangalore) [X]"},
  {"id": "201405", "name": "BASE OEM - Solaris", "lead": "Reddy, B U. (Nokia - IN/Bangalore) [X]"},
  {"id": "223363", "name": "BFD", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "201304", "name": "Base - AFAgent", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201227", "name": "Base - Agent Configs", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201428", "name": "Base - BM Deploytools", "lead": "Anil Hatte (Nokia)"},
  {"id": "201305", "name": "Base - BRMAgent", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201314", "name": "Base - CAF HTTPCL", "lead": "Pavan Marulappa (Nokia)"},
  {"id": "201315", "name": "Base - CAF HTTPSV", "lead": "Pavan Marulappa (Nokia)"},
  {"id": "201379", "name": "Base - CAF IP Routing", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201271", "name": "Base - CMRepo CLI", "lead": "Roopa HS (Nokia)"},
  {"id": "201273", "name": "Base - CMRepo ConfD", "lead": "Roopa HS (Nokia)"},
  {"id": "201318", "name": "Base - CMRepo HA", "lead": "Roopa HS (Nokia)"},
  {"id": "201312", "name": "Base - CMRepo Proxy", "lead": "Roopa HS (Nokia)"},
  {"id": "201313", "name": "Base - CMRepo Relay", "lead": "Roopa HS (Nokia)"},
  {"id": "201203", "name": "Base - CMRepo Schema", "lead": "Roopa HS (Nokia)"},
  {"id": "201274", "name": "Base - CMRepo Security", "lead": "Roopa HS (Nokia)"},
  {"id": "201204", "name": "Base - CMRepo Server", "lead": "Roopa HS (Nokia)"},
  {"id": "201272", "name": "Base - CMRepo Tools", "lead": "Roopa HS (Nokia)"},
  {"id": "201275", "name": "Base - Customizing", "lead": "Simran Firdose (Nokia)"},
  {"id": "201212", "name": "Base - FM Agent", "lead": "Minisha Das (Nokia)"},
  {"id": "201306", "name": "Base - FMProcessor", "lead": "Minisha Das (Nokia)"},
  {"id": "201434", "name": "Base - IBI Automation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201323", "name": "Base - IBI BNGLB", "lead": ""},
  {"id": "201433", "name": "Base - IBI Preparation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201430", "name": "Base - IBI TIAMS ATCA", "lead": "Anil Hatte (Nokia)"},
  {"id": "201431", "name": "Base - IBI TIAMS HP", "lead": "Anil Hatte (Nokia)"},
  {"id": "201298", "name": "Base - MW AUDIT RECOVERY", "lead": "Shashank Garg (Nokia)"},
  {"id": "201220", "name": "Base - MW CLM CIPA", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201221", "name": "Base - MW CONTEXT", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201381", "name": "Base - MW DPDK", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201299", "name": "Base - MW DYNAMIC COUNTER", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201330", "name": "Base - MW ELK", "lead": "Shashank Garg (Nokia)"},
  {"id": "201222", "name": "Base - MW EVENT", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201208", "name": "Base - MW FM Producer", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201223", "name": "Base - MW IPALIAS", "lead": "Avinob Aich (Nokia)"},
  {"id": "201291", "name": "Base - MW NM COM", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201207", "name": "Base - MW PM Producer", "lead": "Soumyashree Routray (EXT-Nokia)"},
  {"id": "201324", "name": "Base - MW RDKAFKA", "lead": "Jha, Vibhuti (Nokia - IN/Bangalore) [X]"},
  {"id": "201390", "name": "Base - MW SECURITY", "lead": "Anil Hatte (Nokia)"},
  {"id": "201397", "name": "Base - MW SECURITY (HIDS)", "lead": "Anil Hatte (Nokia)"},
  {"id": "201293", "name": "Base - MW SNM", "lead": "Deepthi P (Nokia)"},
  {"id": "201218", "name": "Base - MW SNMP", "lead": "Jha, Vibhuti (Nokia - IN/Bangalore) [X]"},
  {"id": "201294", "name": "Base - MW STATISTIC COUNTER", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201302", "name": "Base - MW Smart Processor", "lead": "Jha, Vibhuti (Nokia - IN/Bangalore) [X]"},
  {"id": "201295", "name": "Base - MW TICKET", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201296", "name": "Base - MW TIMER", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201297", "name": "Base - MW TOOLS", "lead": "Jha, Vibhuti (Nokia - IN/Bangalore) [X]"},
  {"id": "201321", "name": "Base - MW TRACE", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201325", "name": "Base - MW TSP Proxy", "lead": ""},
  {"id": "201494", "name": "Base - NEBR", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201316", "name": "Base - Nemlib", "lead": "Roopa HS (Nokia)"},
  {"id": "201214", "name": "Base - OAM ATL", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201332", "name": "Base - OAM CM", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201215", "name": "Base - OAM HWM", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201216", "name": "Base - OAM PM", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201303", "name": "Base - OAM SLT", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201224", "name": "Base - OAM SWM", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "200379", "name": "Base - OEM ATCA Log Collector", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "200378", "name": "Base - OEM ATCA eSW framework", "lead": "Anil Hatte (Nokia)"},
  {"id": "201288", "name": "Base - OEM Event Adaptations", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201496", "name": "Base - OEM FSR", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201497", "name": "Base - OEM First Installation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201401", "name": "Base - OEM HP eSW framework", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201425", "name": "Base - OEM IBI DataMigration", "lead": "Anil Hatte (Nokia)"},
  {"id": "201426", "name": "Base - OEM IBI PluginScripts", "lead": "Anil Hatte (Nokia)"},
  {"id": "201225", "name": "Base - OEM ICCM", "lead": "Minisha Das (Nokia)"},
  {"id": "201388", "name": "Base - OEM Image based Installation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201289", "name": "Base - OEM Integration", "lead": "Anil Hatte (Nokia)"},
  {"id": "201498", "name": "Base - OEM MediaBuild", "lead": "Anil Hatte (Nokia)"},
  {"id": "201398", "name": "Base - OEM SECURITY (Hardening BB)", "lead": "Anil Hatte (Nokia)"},
  {"id": "201500", "name": "Base - OEM Update Installation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201424", "name": "Base - One Step Upgrade", "lead": "Anil Hatte (Nokia)"},
  {"id": "201307", "name": "Base - PMProcessor", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201226", "name": "Base - RtpSWAgent", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201501", "name": "Base - SWAP", "lead": "Anil Hatte (Nokia)"},
  {"id": "201503", "name": "Base - SWRepo Tools", "lead": "Anil Hatte (Nokia)"},
  {"id": "201429", "name": "Base - SwRepo GUI", "lead": "Anil Hatte (Nokia)"},
  {"id": "201432", "name": "Base - SwRepo HA", "lead": "Anil Hatte (Nokia)"},
  {"id": "201427", "name": "Base - VI Deploytools", "lead": "Anil Hatte (Nokia)"},
  {"id": "201409", "name": "Base - VI Integration", "lead": "Anil Hatte (Nokia)"},
  {"id": "201423", "name": "Base - VI Upgrade", "lead": "Anil Hatte (Nokia)"},
  {"id": "201404", "name": "Base - Virtual Platform", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201419", "name": "Base - YUM Based Update", "lead": "Anil Hatte (Nokia)"},
  {"id": "201309", "name": "Base \u2013 CNUM", "lead": "Minisha Das (Nokia)"},
  {"id": "279956", "name": "Base-CentOS", "lead": "Simran Firdose (Nokia)"},
  {"id": "279958", "name": "Base-RHEL", "lead": "Simran Firdose (Nokia)"},
  {"id": "279957", "name": "Base-Rocky", "lead": "Simran Firdose (Nokia)"},
  {"id": "201476", "name": "CFX - Admin Process", "lead": "Reshma Surajan (Nokia)"},
  {"id": "200576", "name": "CFX - Black List Process", "lead": "Alla Phani Charan Reddy (Nokia)"},
  {"id": "201486", "name": "CFX - Border Control Service", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201480", "name": "CFX - CSCF - SigComp-Library", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201481", "name": "CFX - CSCF - SigComp-Manager", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201173", "name": "CFX - CSCF All Components", "lead": "Charu, Charu (Nokia - IN/Bangalore) [X]"},
  {"id": "200562", "name": "CFX - CSCF BGCF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "200574", "name": "CFX - CSCF Boarder Gateway Control Function", "lead": "Monika Raghuvanshi (Nokia)"},
  {"id": "200373", "name": "CFX - CSCF CTX Garbage Collector", "lead": "Reshma Surajan (Nokia)"},
  {"id": "201478", "name": "CFX - CSCF Customizing", "lead": "Veeresh P M (Nokia)"},
  {"id": "201263", "name": "CFX - CSCF DB-Interface", "lead": ""},
  {"id": "200563", "name": "CFX - CSCF EATF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "200565", "name": "CFX - CSCF FTP Push", "lead": "Anu Antony (Nokia)"},
  {"id": "200561", "name": "CFX - CSCF IBCF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "200564", "name": "CFX - CSCF ICSCF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "201174", "name": "CFX - CSCF IP-Dispatcher", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "201367", "name": "CFX - CSCF IP-Dispatcher-WS", "lead": "Reshma Surajan (Nokia)"},
  {"id": "200558", "name": "CFX - CSCF Lawful Interception", "lead": "Veeresh P M (Nokia)"},
  {"id": "201488", "name": "CFX - CSCF Message packer Gq, Rx, E2", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "200555", "name": "CFX - CSCF Online Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "200559", "name": "CFX - CSCF PCSCF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "201175", "name": "CFX - CSCF Platform related components", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "200556", "name": "CFX - CSCF Postpaid Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "201485", "name": "CFX - CSCF Registration Components", "lead": "Reshma Surajan (Nokia)"},
  {"id": "200560", "name": "CFX - CSCF SCSCF Charging", "lead": "Anu Antony (Nokia)"},
  {"id": "201394", "name": "CFX - CSCF Security", "lead": "K, Pooja 1. (Nokia - IN/Bangalore) [X]"},
  {"id": "201176", "name": "CFX - CSCF Subscriber Tracing Agent", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201266", "name": "CFX - CSCF TCP Dispatcher", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "201474", "name": "CFX - CSCF User Manager", "lead": "Reshma Surajan (Nokia)"},
  {"id": "201490", "name": "CFX - CSCF WebRTC Gateway Control Function", "lead": ""},
  {"id": "201267", "name": "CFX - CSCF-DNS-Core", "lead": "Ragini K (Nokia)"},
  {"id": "200575", "name": "CFX - CSCF-I-Role", "lead": "Chaithra D G (Nokia)"},
  {"id": "201378", "name": "CFX - CSCF-Overload Control", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "200371", "name": "CFX - CSCF-P-Role Gq Sess Mgr", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201484", "name": "CFX - CSCF-P-Role Registration Manager", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201369", "name": "CFX - CSCF-P-Role Session Manager", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201491", "name": "CFX - CSCF-P-Role-SA-Manager", "lead": "T Anil Kumar (Nokia)"},
  {"id": "200572", "name": "CFX - CSCF-Roles-Common Part", "lead": "Alla Phani Charan Reddy (Nokia)"},
  {"id": "201477", "name": "CFX - CSCF-S-Role-Registration-Manager", "lead": "Reshma Surajan (Nokia)"},
  {"id": "200587", "name": "CFX - CSCF-S-Role-SC", "lead": "Harish 2. R (Nokia)"},
  {"id": "200571", "name": "CFX - CSCF-S-Role-Session-Manager", "lead": "R G Kiran Kumar (Nokia)"},
  {"id": "201268", "name": "CFX - CSCF-SAPI", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201368", "name": "CFX - CSCF-SDP-Parser", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "200577", "name": "CFX - CSCF-SIP-Parser", "lead": "Aditi Kumari (Nokia)"},
  {"id": "200573", "name": "CFX - CSCF-SIP-TA-Handling", "lead": "Alla Phani Charan Reddy (Nokia)"},
  {"id": "201370", "name": "CFX - CSCF-UDP Dispatcher", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "200585", "name": "CFX - Emergency Access Transfer Function", "lead": "Chaithra D G (Nokia)"},
  {"id": "200568", "name": "CFX - FEE Emergency", "lead": "P Malvika Reddy (Nokia)"},
  {"id": "200569", "name": "CFX - FEE LIF", "lead": "B Pavan Kumar (Nokia)"},
  {"id": "200570", "name": "CFX - FEE Stack", "lead": "Krischita Rao (Nokia)"},
  {"id": "200567", "name": "CFX - FEE Transcoding", "lead": "Abhishek 1. Chakraborty (Nokia)"},
  {"id": "204155", "name": "CFX - HTTPCS", "lead": "Abhishek 1. Chakraborty (Nokia)"},
  {"id": "201238", "name": "CFX - HotFixes", "lead": ""},
  {"id": "201482", "name": "CFX - IBCF Role", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201201", "name": "CFX - ICM Tools", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201372", "name": "CFX - IPF-Dispatcher", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "201373", "name": "CFX - IPSec-Dispatcher", "lead": "Sarvesh 1. Singh (Nokia)"},
  {"id": "201371", "name": "CFX - Internode Communication Manager", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "200589", "name": "CFX - LTH", "lead": "Monika Raghuvanshi (Nokia)"},
  {"id": "200581", "name": "CFX - Local Services", "lead": "Abhinav Utkarsh (Nokia)"},
  {"id": "200583", "name": "CFX - Message Manipulation", "lead": "Chaithra D G (Nokia)"},
  {"id": "200582", "name": "CFX - Mobility Control Function on S-CSCF", "lead": "Prabhakar Bharti (Nokia)"},
  {"id": "201380", "name": "CFX - NPZA PH", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "200586", "name": "CFX - Node Monitor", "lead": "Aditi Kumari (Nokia)"},
  {"id": "201475", "name": "CFX - Observation Manager", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "200554", "name": "CFX - Performance", "lead": "Reshma Surajan (Nokia)"},
  {"id": "201375", "name": "CFX - Persistence Manager", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201479", "name": "CFX - RegAnalyzer Tool", "lead": "Anu Antony (Nokia)"},
  {"id": "200588", "name": "CFX - Resource Management for Application Servers", "lead": "Abhinav Utkarsh (Nokia)"},
  {"id": "200557", "name": "CFX - Rf Interface", "lead": "Anu Antony (Nokia)"},
  {"id": "201376", "name": "CFX - Rtta Realtime traffica application", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201483", "name": "CFX - SLA Monitoring for IBCF", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "201264", "name": "CFX - STUN Protocol Handler", "lead": "Pavan Thetamada (Nokia)"},
  {"id": "200566", "name": "CFX - Service Execution Engine on CSCF", "lead": "Krischita Rao (Nokia)"},
  {"id": "201406", "name": "CFX - StateDB template", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "201489", "name": "CFX - WebRTC Client", "lead": ""},
  {"id": "201265", "name": "CFX - Webrtc Websocket protocol handler", "lead": "Reshma Surajan (Nokia)"},
  {"id": "201240", "name": "CFX \u2013 HTTPCS", "lead": "Krischita Rao (Nokia)"},
  {"id": "201246", "name": "CFX \u2013 LCR VM", "lead": "Prikshit Prikshit (Nokia) [X]"},
  {"id": "200580", "name": "CFX-CSCF-ECSCF-SM", "lead": "R G Kiran Kumar (Nokia)"},
  {"id": "200578", "name": "CFX-CSCF-STI-AS", "lead": "Chaithra D G (Nokia)"},
  {"id": "200579", "name": "CFX-CSCF-STI-VS", "lead": "Harish 2. R (Nokia)"},
  {"id": "312650", "name": "CFX-LCR-CNF", "lead": ""},
  {"id": "312651", "name": "CFX-cnSBA-N5", "lead": ""},
  {"id": "312652", "name": "CFX-vtap-edgeProxy", "lead": ""},
  {"id": "231251", "name": "CFX_CCTF", "lead": "Alla Phani Charan Reddy (Nokia)"},
  {"id": "231250", "name": "CFX_CICD", "lead": "B Pavan Kumar (Nokia)"},
  {"id": "201231", "name": "Customer Solution Configuration", "lead": ""},
  {"id": "223358", "name": "DBM", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "223359", "name": "DBSH", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "204466", "name": "DOC - Customer Documentation", "lead": ""},
  {"id": "223360", "name": "Envoy", "lead": "Gaurav K. Gupta (Nokia)"},
  {"id": "204351", "name": "FRS - Feature Request Specification", "lead": ""},
  {"id": "201202", "name": "ICM", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201326", "name": "IMS - AuditRecovery BB", "lead": "Shashank Garg (Nokia)"},
  {"id": "201239", "name": "IMS - CLI Tool", "lead": ""},
  {"id": "201236", "name": "IMS - CM Production and Tooling", "lead": "Manikandan, Vijayganesh (Nokia - IN/Bangalore)"},
  {"id": "201317", "name": "IMS - ConfD", "lead": "Roopa HS (Nokia)"},
  {"id": "201384", "name": "IMS - Consul BB", "lead": "Shashank Garg (Nokia)"},
  {"id": "201327", "name": "IMS - HTTPCL", "lead": "Pavan Marulappa (Nokia)"},
  {"id": "201328", "name": "IMS - HTTPSV", "lead": "Pavan Marulappa (Nokia)"},
  {"id": "200375", "name": "IMS - IMS OOD", "lead": "Vinod, Mythili (Nokia - IN/Bangalore) [X]"},
  {"id": "201395", "name": "IMS - IMS Security", "lead": "Anil Hatte (Nokia)"},
  {"id": "201399", "name": "IMS - IMS Security (Firewall)", "lead": "Anil Hatte (Nokia)"},
  {"id": "201322", "name": "IMS - IMS Serviceability", "lead": "Anil Hatte (Nokia)"},
  {"id": "201400", "name": "IMS - IMS Serviceability (Plpat)", "lead": "Anil Hatte (Nokia)"},
  {"id": "201421", "name": "IMS - IMS Upgrade Framework", "lead": "Anil Hatte (Nokia)"},
  {"id": "201383", "name": "IMS - IPRoute BB", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201420", "name": "IMS - Image Creation", "lead": "Anil Hatte (Nokia)"},
  {"id": "201396", "name": "IMS - Install Server", "lead": "Anil Hatte (Nokia)"},
  {"id": "201308", "name": "IMS - KAFKA BB", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201209", "name": "IMS - KMF Vault Agent", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201210", "name": "IMS - KMF Vault Mon", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201211", "name": "IMS - Key Management BB", "lead": "Sanjay 1. Yadav (Nokia) [X]"},
  {"id": "201301", "name": "IMS - NSN Netact", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201413", "name": "IMS - NeVe Release Notes", "lead": "Sanjay Bhadauria (Nokia)"},
  {"id": "201300", "name": "IMS - NetAct Adaptations", "lead": "Soumya 1. Banerjee (Nokia)"},
  {"id": "201310", "name": "IMS - OAM Security", "lead": "Anil Hatte (Nokia)"},
  {"id": "201229", "name": "IMS - Open NVS", "lead": "Deepak Sg (Nokia)"},
  {"id": "201422", "name": "IMS - Patch Tool", "lead": "Anil Hatte (Nokia)"},
  {"id": "201377", "name": "IMS - Trace Analyze Tools", "lead": "Ranjan Choudhury, Nikash (Nokia - IN/Bangalore)"},
  {"id": "201232", "name": "IMS - iNUM", "lead": ""},
  {"id": "201237", "name": "IMS All Components - Customer", "lead": "Santosh Nayak (Nokia)"},
  {"id": "205056", "name": "IMS \u2013 Diameter Dispatcher", "lead": "Wally Zhao (Nokia)"},
  {"id": "223361", "name": "IpSecd", "lead": "Sarvesh 1. Singh (Nokia)"},
  {"id": "223366", "name": "Ipfd", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "336452", "name": "KFKP", "lead": "Sachinkumar Imagoudanavar (Nokia)"},
  {"id": "336451", "name": "KPP", "lead": "Sachinkumar Imagoudanavar (Nokia)"},
  {"id": "336453", "name": "Kafka", "lead": "Sachinkumar Imagoudanavar (Nokia)"},
  {"id": "256759", "name": "LGF_Documentation", "lead": "Sugumar Baskaran (Nokia)"},
  {"id": "201247", "name": "Micocfx-NCSCustomisation", "lead": "Ajith K S (Nokia)"},
  {"id": "208253", "name": "Microcfx \u2013 NCOM Adaptation", "lead": "Vaitheeswaran Gopal (Nokia)"},
  {"id": "201248", "name": "Microcfx-CRDB", "lead": "Soubhagya B. Bellad (Nokia)"},
  {"id": "201249", "name": "Microcfx-Deployment", "lead": "Vaitheeswaran Gopal (Nokia)"},
  {"id": "201550", "name": "Microcfx-ImageBuild", "lead": "Nikhil S R (Nokia)"},
  {"id": "201551", "name": "Microcfx-NetAct", "lead": "Chaman Chaturvedi (Nokia)"},
  {"id": "201552", "name": "Microcfx-Networking", "lead": "Nikhil S R (Nokia)"},
  {"id": "201559", "name": "Microcfx-OAMClients", "lead": "Chaman Chaturvedi (Nokia)"},
  {"id": "201553", "name": "Microcfx-Opcli", "lead": "Vaitheeswaran Gopal (Nokia)"},
  {"id": "201554", "name": "Microcfx-Orchestrator", "lead": "Nikhil S R (Nokia)"},
  {"id": "201555", "name": "Microcfx-PlaTo", "lead": "Chaman Chaturvedi (Nokia)"},
  {"id": "208252", "name": "Microcfx-Resources", "lead": "Nikhil S R (Nokia)"},
  {"id": "201556", "name": "Microcfx-Routing", "lead": "Nikhil S R (Nokia)"},
  {"id": "201557", "name": "Microcfx-Security", "lead": "Nikhil S R (Nokia)"},
  {"id": "201558", "name": "Microcfx-Upgrade", "lead": "Singh, Vikas 9. (Nokia - IN/Bangalore) [X]"},
  {"id": "223357", "name": "Monitoring Tool", "lead": "Shashank Garg (Nokia)"},
  {"id": "201407", "name": "Openstack - CBAM", "lead": "Khasimvali Gullagunta (Nokia)"},
  {"id": "223365", "name": "PM", "lead": "Shaw, Shashi (Nokia - IN/Bangalore)"},
  {"id": "201411", "name": "RedisDB", "lead": "Soubhagya B. Bellad (Nokia)"},
  {"id": "223362", "name": "Vnfrm", "lead": "Shankar Arkasali (Nokia)"},
  {"id": "201382", "name": "XYZ - CSCF Module Test Environment", "lead": "G M, Meghana (Nokia - IN/Bangalore) [X]"},
  {"id": "201386", "name": "XYZ - Customization Tools", "lead": "Roopa HS (Nokia)"},
  {"id": "201234", "name": "XYZ - IPS Test Scripts", "lead": ""},
  {"id": "201487", "name": "XYZ - TPD Map", "lead": "Ragini K (Nokia)"},
  {"id": "201416", "name": "XYZ - Test Tools for IMS", "lead": "Samantaray Biswanath Das (Nokia)"},
  {"id": "200584", "name": "XYZ - TriggetPointEditor", "lead": "Prabhakar Bharti (Nokia)"},
  {"id": "326651", "name": "Zts", "lead": "Santosh Nayak (Nokia)"},
]

# ── Internal lookup indexes (built once at import) ────────────────────────────
_BY_ID   = {c["id"]:   c for c in COMPONENTS}
_BY_NAME = {c["name"].lower(): c for c in COMPONENTS}


# ── Public helpers ────────────────────────────────────────────────────────────

def by_id(component_id: str) -> dict | None:
    """Return component dict by its Jira numeric ID, or None."""
    return _BY_ID.get(str(component_id))


def by_name(name: str) -> dict | None:
    """Return component dict by exact name (case-insensitive), or None."""
    return _BY_NAME.get(name.lower())


def find(keyword: str) -> list:
    """Return all components whose name contains keyword (case-insensitive)."""
    kw = keyword.lower()
    return [c for c in COMPONENTS if kw in c["name"].lower()]


def all_components() -> list:
    """Return a copy of the full component list."""
    return list(COMPONENTS)


# ── CLI: --refresh re-fetches from Jira and prints the new list ───────────────
def _refresh():
    import json
    script_dir = os.path.dirname(os.path.abspath(__file__))
    generated_dir = os.path.join(os.path.dirname(script_dir), "generated")

    try:
        from jira import JIRA
    except ImportError:
        print("pip install jira", file=sys.stderr); sys.exit(1)

    creds_file = os.environ.get("JIRA_CREDENTIALS_FILE", "JiraAccess.txt")
    user  = os.environ.get("JIRA_USER")
    token = os.environ.get("JIRA_TOKEN")
    if not (user and token):
        with open(creds_file) as f:
            lines = [l.strip() for l in f if l.strip()]
        user, token = lines[0], lines[1]

    jira = JIRA(server="https://jiradc2.ext.net.nokia.com/", token_auth=token)
    components = jira.project_components("CFXFM")
    data = sorted(
        [{"id": c.id, "name": c.name, "lead": getattr(getattr(c, "lead", None), "displayName", "")}
         for c in components],
        key=lambda x: x["name"]
    )
    os.makedirs(generated_dir, exist_ok=True)
    out = os.path.join(generated_dir, "cfxfm_components.json")
    with open(out, "w", encoding="utf-8") as fp:
        json.dump(data, fp, indent=2, ensure_ascii=False)
    print(f"Fetched {len(data)} components -> {out}")
    print("Now paste the new COMPONENTS list from that JSON into this file and update COMPONENTS_FETCHED.")


if __name__ == "__main__":
    if "--refresh" in sys.argv:
        _refresh()
    else:
        print(f"CFXFM Components registry  (fetched: {COMPONENTS_FETCHED}, total: {len(COMPONENTS)})")
        keyword = sys.argv[1] if len(sys.argv) > 1 else ""
        if keyword:
            results = find(keyword)
            print(f"\nSearch '{keyword}' -> {len(results)} match(es):")
            for c in results:
                print(f"  [{c['id']}] {c['name']}  (lead: {c['lead'] or 'none'})")
        else:
            for c in COMPONENTS:
                print(f"  [{c['id']}] {c['name']}  (lead: {c['lead'] or 'none'})")
