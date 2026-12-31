import os,asyncio,random,json,logging,pytz,psycopg2
from datetime import datetime,timedelta,date
from psycopg2.extras import Json
import telethon.tl.types as T
from telethon import TelegramClient,events,Button,errors
from telethon.sessions import StringSession
from telethon.tl.functions.account import ReportPeerRequest
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import InputReportReasonSpam,InputReportReasonViolence,InputReportReasonPornography,InputReportReasonFake,InputReportReasonChildAbuse,InputReportReasonCopyright,InputReportReasonPersonalDetails,InputReportReasonOther,ReactionEmoji
API_ID=int(os.environ["API_ID"])
API_HASH=os.environ["API_HASH"]
BOT_TOKEN=os.environ["BOT_TOKEN"]
OWNER_ID=int(os.environ["OWNER_ID"])
REPORT_GROUP=os.environ.get("REPORT_GROUP","-1002954867393")
DB_URL=os.environ.get("DATABASE_URL")
if DB_URL and DB_URL.startswith("postgres://"): DB_URL=DB_URL.replace("postgres://","postgresql://",1)
DB=bool(DB_URL)
D_DIR=os.environ.get("DATA_DIR","/app/data")
S_DIR=os.path.join(D_DIR,"Samsung Galaxy M31")
SH_DIR=os.path.join(D_DIR,"Shared_Sessions")
os.makedirs(S_DIR,exist_ok=True); os.makedirs(SH_DIR,exist_ok=True)
D_FILE=os.path.join(D_DIR,"data.json")
B_SESS=os.path.join(D_DIR,"bot_session")
logging.basicConfig(filename=os.path.join(D_DIR,"bot.log"),level=logging.DEBUG,format="%(asctime)s - %(levelname)s - %(message)s")
h=logging.StreamHandler(); h.setLevel(logging.INFO); logging.getLogger().addHandler(h)
_E='6219796119933683821'
EM={k:_E for k in 'star fire like dislike heart crown rocket check warning info gear trash add list report profile bot account manual send block reaction start time admin remove subscription hour week days months lock group post'.split()}
EM.update({'fire':'6136464120779638846','like':'6298747815086524010','dislike':'6298675732650395252','heart':'6255963511252322252','crown':'6298670698948724690','rocket':'6298555228752971886','check':'6222247670086371092','warning':'6222247670086371092','info':'6296514655430903710','gear':'6219549292458150316','trash':'6296140830067395531','add':'6255593645848660539','report':'6222247670086371092','profile':'6298747815086524010','bot':'6104631352190043951','account':'5453969572354878612','manual':'6298299463450494630','admin':'6298555228752971886'})
ADMINS,REFERRALS,REPORT_HISTORY,USER_STATE,MANUAL_DATES,REMINDERS={},{},{},{},{},{}
Q=asyncio.Queue(); CUR_OP=None; bot=None
RR={'1':('Spam',InputReportReasonSpam(),'This content is spam'),'2':('Fake',InputReportReasonFake(),'This content is fake'),'3':('Violence',InputReportReasonViolence(),'This content contains violence'),'4':('Adult Content',InputReportReasonPornography(),'This content contains adult material'),'5':('Child Abuse',InputReportReasonChildAbuse(),'This content involves child abuse'),'6':('Copyright',InputReportReasonCopyright(),'This content violates copyright'),'7':('Personal Details',InputReportReasonPersonalDetails(),'This content exposes personal details'),'8':('Other',InputReportReasonOther(),'Reported by bot - other reason'),'9':('Scam',InputReportReasonFake(),'This channel/post/user is a scam')}
SCAM=["Fraudulent investment scheme.","Phony crypto giveaway channel.","Phishing attempt stealing personal info.","Fake account impersonating a business.","Bot tricking users into sending money.","Channel spreading misleading financial info.","Pyramid scheme and false promises.","Links to scam websites stealing credentials.","Fake profile used for romance scams.","Scam operation with fake offers.","Pump-and-dump crypto scam group.","Fake lottery winnings scam.","Scamming people with fake job offers.","Classic advance-fee scam."]
RO={'1':(ReactionEmoji(emoticon='🤬'),'Angry'),'2':(ReactionEmoji(emoticon='😡'),'Mad'),'3':(ReactionEmoji(emoticon='👎'),'Dislike'),'4':(ReactionEmoji(emoticon='🤮'),'Vomit'),'5':(ReactionEmoji(emoticon='🖕'),'Middle Finger'),'6':(ReactionEmoji(emoticon='😢'),'Sad'),'7':(ReactionEmoji(emoticon='💔'),'Broken Heart'),'8':(ReactionEmoji(emoticon='💩'),'Poop'),'random':(None,'Random')}
RT={'api':{'name':'API Report'},'request':{'name':'Request Report'},'manual':{'name':'Manual Report'}}
def conn(): return psycopg2.connect(DB_URL)
def init_db():
    if not DB: return
    c=conn()
    try:
        cur=c.cursor()
        cur.execute("CREATE TABLE IF NOT EXISTS bot_state (id INTEGER PRIMARY KEY, data JSONB);")
        cur.execute("CREATE TABLE IF NOT EXISTS bot_sessions (user_id BIGINT, phone TEXT, session_str TEXT, is_shared BOOLEAN, PRIMARY KEY (user_id, phone, is_shared));")
        c.commit(); cur.close(); logging.info("Database tables ensured.")
    finally: c.close()
def save_sess_db(uid,ph,sstr,sh=False):
    if not DB: return
    c=conn()
    try:
        cur=c.cursor()
        cur.execute("INSERT INTO bot_sessions VALUES (%s,%s,%s,%s) ON CONFLICT (user_id,phone,is_shared) DO UPDATE SET session_str=EXCLUDED.session_str;",(uid,ph,sstr,sh))
        c.commit(); cur.close()
    finally: c.close()
def del_sess_db(uid,ph):
    if not DB: return
    c=conn()
    try:
        cur=c.cursor()
        cur.execute("DELETE FROM bot_sessions WHERE phone=%s AND (user_id=%s OR is_shared=TRUE);",(ph,uid))
        c.commit(); cur.close()
    finally: c.close()
def sync_sess():
    if not DB: return
    c=conn()
    try:
        cur=c.cursor()
        cur.execute("SELECT user_id,phone,session_str,is_shared FROM bot_sessions;")
        for uid,ph,sstr,sh in cur.fetchall():
            p=SH_DIR if sh else S_DIR
            pre="" if sh else f"{uid}_"
            open(os.path.join(p,f"{pre}{ph}.session"),"w").write(sstr)
        cur.close()
    finally: c.close()
def save_data():
    d={'admins':{str(k):{'expires':v['expires'].isoformat(),'activated':v['activated'].isoformat()} for k,v in ADMINS.items()},'referrals':{str(k):v for k,v in REFERRALS.items()},'report_history':{str(k):[t.isoformat() for t in v] for k,v in REPORT_HISTORY.items()},'manual_dates':{str(k):v.isoformat() for k,v in MANUAL_DATES.items()}}
    if DB:
        c=conn()
        try:
            cur=c.cursor()
            cur.execute("INSERT INTO bot_state VALUES (1,%s) ON CONFLICT (id) DO UPDATE SET data=EXCLUDED.data;",(Json(d),))
            c.commit(); cur.close()
        finally: c.close()
    else: json.dump(d,open(D_FILE,'w'))
def load_data():
    global ADMINS,REFERRALS,REPORT_HISTORY,MANUAL_DATES
    try:
        if DB:
            c=conn()
            try:
                cur=c.cursor(); cur.execute("SELECT data FROM bot_state WHERE id=1;"); row=cur.fetchone(); cur.close()
            finally: c.close()
            d=json.loads(row[0]) if (row and row[0]) else {}
            if not d: return
        else: d=json.load(open(D_FILE))
        ADMINS={int(k):{'expires':datetime.fromisoformat(v['expires']),'activated':datetime.fromisoformat(v['activated'])} for k,v in d.get('admins',{}).items()}
        REFERRALS={int(k):v for k,v in d.get('referrals',{}).items()}
        REPORT_HISTORY={int(k):[datetime.fromisoformat(t) for t in v] for k,v in d.get('report_history',{}).items()}
        MANUAL_DATES={int(k):datetime.fromisoformat(v).date() for k,v in d.get('manual_dates',{}).items()}
    except Exception as e: logging.warning(f"Load err: {e}")
def get_sessions(uid):
    return [f for f in os.listdir(S_DIR) if f.startswith(f"{uid}_") and f.endswith(".session")]+[f for f in os.listdir(SH_DIR) if f.endswith(".session")]
def save_sess(uid,ph,sstr,sh=False):
    p=SH_DIR if sh else S_DIR
    pre="" if sh else f"{uid}_"
    open(os.path.join(p,f"{pre}{ph}.session"),"w").write(sstr)
    save_sess_db(uid,ph,sstr,sh)
def mk(text,data,style='primary',em=None):
    if isinstance(data,str): data=data.encode("utf-8")
    return {"text":text,"callback_data":data,"style":style,"icon_custom_emoji_id":int(em) if em else None}
def kb(rows):
    out=[]
    for r in rows:
        row=[]
        for b in r:
            txt,dat,st,em=b["text"],b["callback_data"],b["style"],b.get("icon_custom_emoji_id")
            try: row.append(Button.inline(txt,dat,style=st if st in ("primary","success","danger") else None,icon=em))
            except (TypeError,AttributeError):
                try:
                    KBS=getattr(T,"KeyboardButtonStyle",None); KBC=getattr(T,"KeyboardButtonCallback",None)
                    if KBS and KBC: row.append(KBC(text=txt,data=dat,style=KBS(bg_primary=st=="primary",bg_danger=st=="danger",bg_success=st=="success",icon=int(em) if em else None)))
                    else: row.append(Button.inline(txt,dat))
                except Exception: row.append(Button.inline(txt,dat))
        out.append(row)
    return out
def reason_kb():
    return kb([[mk(RR['1'][0],'1','primary',EM['report']),mk(RR['2'][0],'2','primary',EM['report'])],[mk(RR['3'][0],'3','danger',EM['warning'])],[mk(RR['4'][0],'4','danger',EM['report']),mk(RR['5'][0],'5','danger',EM['report'])],[mk(RR['6'][0],'6','primary',EM['info'])],[mk(RR['7'][0],'7','warning',EM['warning']),mk(RR['8'][0],'8','warning',EM['warning'])],[mk(RR['9'][0],'9','danger',EM['warning'])]])
def type_kb():
    return kb([[mk(RT['api']['name'],'api','primary',EM['rocket']),mk(RT['request']['name'],'request','warning',EM['lock'])],[mk(RT['manual']['name'],'manual','success',EM['manual'])]])
def react_kb():
    return kb([[mk(RO['1'][1],'1','primary',EM['reaction']),mk(RO['2'][1],'2','primary',EM['reaction'])],[mk(RO['3'][1],'3','danger',EM['dislike'])],[mk(RO['4'][1],'4','danger',EM['reaction']),mk(RO['5'][1],'5','danger',EM['reaction'])],[mk(RO['6'][1],'6','warning',EM['heart'])],[mk(RO['7'][1],'7','primary',EM['heart']),mk(RO['8'][1],'8','primary',EM['heart'])],[mk(RO['random'][1],'random','success',EM['star'])]])
async def check_pen(uid,now):
    REPORT_HISTORY.setdefault(uid,[]).append(now)
    REPORT_HISTORY[uid]=[t for t in REPORT_HISTORY[uid] if now-t<=timedelta(hours=1)]
    if len(REPORT_HISTORY[uid])>=3 and uid in ADMINS:
        ADMINS[uid]['expires']-=timedelta(hours=15); save_data()
        return f"Penalty: 15 hours deducted.\nNew expiration: {ADMINS[uid]['expires'].strftime('%Y-%m-%d %H:%M:%S')}"
    return None
async def send_grp(op,target,tid,msg):
    try:
        t="Multiple posts" if isinstance(target,list) else (target or "Unknown")
        await bot.send_message(REPORT_GROUP,f"Operation: {op}\nTarget: {t} (ID: {tid or 'Unknown'})\n{msg}")
    except Exception as e: logging.error(f"grp err: {e}")
async def join_ch(client,entity,sf):
    try: await client(JoinChannelRequest(entity)); return True
    except errors.UserAlreadyParticipantError: return True
    except Exception as e: logging.error(f"join {sf}: {e}"); return False
async def remind(uid,event):
    await asyncio.sleep(120)
    if uid in USER_STATE and USER_STATE[uid].get('queued'):
        try: await event.reply("کجایی؟ بیا ریپورتتو بزن دیگه!")
        except Exception: pass
    REMINDERS.pop(uid,None)
async def proc_op(uid,op,event,st):
    global CUR_OP
    if CUR_OP and CUR_OP!=uid:
        await event.reply("یک نفر دیگر در حال ریپورت است. لطفاً صبر کنید." if op in ['report','report_post','report_profile','report_bot','report_account','manual_report'] else "Please wait.")
        st['queued']=True; await Q.put((uid,op,event,st)); REMINDERS[uid]=asyncio.create_task(remind(uid,event)); return False
    CUR_OP=uid; return True
async def rel_op():
    global CUR_OP
    CUR_OP=None
    if not Q.empty():
        uid,op,event,st=await Q.get()
        if uid in REMINDERS: REMINDERS.pop(uid).cancel()
        st['queued']=False
        await (message_handler(event) if op=='message' else callback_handler(event))
        Q.task_done()
async def start_handler(event):
    uid=event.sender_id; ref=event.pattern_match.group(1); now=datetime.now(pytz.timezone('Asia/Tehran'))
    if ref and uid!=int(ref):
        REFERRALS[uid]=int(ref); save_data()
        try: await bot.send_message(int(ref),f"New user ID {uid} registered via your link!")
        except Exception: pass
    if uid==OWNER_ID or (uid in ADMINS and ADMINS[uid]['expires']>now):
        btns=[
            [mk("Add account",'addaccount','primary',EM['add']),mk("Delete account",'deleteaccount','danger',EM['trash'])],
            [mk("List accounts",'listaccount','success',EM['list'])],
            [mk("List shared accounts",'listsharedaccount','primary',EM['group']),mk("Report channel/group",'report','danger',EM['report'])],
            [mk("Report post",'report_post','danger',EM['post'])],
            [mk("Report profile",'report_profile','danger',EM['profile']),mk("Report bot",'report_bot','danger',EM['bot'])],
            [mk("Report Account",'report_account','danger',EM['account'])],
            [mk("Report Manual",'manual_report','warning',EM['manual']),mk("Send to notoscam",'notoreport','primary',EM['send'])],
            [mk("Block user",'blackuser','danger',EM['block']),mk("Negative reaction",'reaction','warning',EM['reaction'])],
            [mk("Start bot",'startbot','success',EM['start']),mk("Subscription status",'subscription_time','primary',EM['time'])]
        ]
        if uid==OWNER_ID: btns.append([mk("Add shared account",'addsharedaccount','success',EM['add']),mk("Admin panel",'admin_panel','primary',EM['admin'])])
        await event.reply("Please select an option:",buttons=kb(btns),file="https://i.postimg.cc/9XwYfj8k/file-00000000f5148207b2408ebe7290a3fa.png")
    else:
        await event.reply("Contact @OWNERZONlX to subscribe.")
        USER_STATE.pop(uid,None)
async def do_peer(event,st,target,op_name,need_join=False):
    rk=st['reason_key']; reason=RR[rk][1]; cpa=st['count_per_account']; sess=st['sessions'][:st['count']]
    rtype=st.get('report_type','api'); cmsgs=st.get('custom_reasons',[st.get('custom_reason',RR[rk][2])])
    ok,fail,errs,tid=0,0,[],None
    for sf in sess:
        sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
        try:
            cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
            t=target.replace("https://t.me/","").replace("t.me/","") if not target.startswith("@") else target
            ent=await cl.get_entity(t); tid=ent.id
            if need_join and not await join_ch(cl,ent,sf): fail+=1; continue
            for _ in range(cpa):
                msg=random.choice(SCAM) if (rk=='9' and rtype!='manual') else random.choice(cmsgs)
                try:
                    await cl(ReportPeerRequest(peer=ent,reason=reason,message=msg)); ok+=1
                    await asyncio.sleep(6 if rtype=='api' else (random.randint(9,10) if rtype=='request' else random.randint(3,9)))
                except errors.FloodWaitError as e: fail+=1; errs.append(f"{sf}: Flood {e.seconds}s"); break
                except Exception as e: fail+=1; errs.append(f"{sf}: {e}"); break
        except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
        finally:
            if cl: await cl.disconnect()
    msg=f"{op_name} completed\nTarget: {target} (ID: {tid or 'Unknown'})\nReason: {RR[rk][0]}\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp(op_name,target,tid,msg)
async def do_rpost(event,st):
    rk=st['reason_key']; reason=RR[rk][1]; cpa=st['count_per_account']; sess=st['sessions'][:st['count']]
    rtype=st.get('report_type','api'); cmsgs=st.get('custom_reasons',[st.get('custom_reason',RR[rk][2])]); ok,fail,errs,cids=0,0,[],set()
    for link in st['post_links']:
        try:
            parts=link.replace("https://t.me/","").replace("t.me/","").split("/"); ch,mid=parts[0],int(parts[1])
            for sf in sess:
                sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
                try:
                    cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
                    ent=await cl.get_entity("@"+ch if not ch.startswith("@") else ch); cids.add(ent.id)
                    if not await join_ch(cl,ent,sf): fail+=1; continue
                    if not await cl.get_messages(ent,ids=mid): fail+=1; continue
                    for _ in range(cpa):
                        msg=random.choice(SCAM) if (rk=='9' and rtype!='manual') else random.choice(cmsgs)
                        await cl(ReportPeerRequest(peer=ent,reason=reason,message=msg)); ok+=1
                        await asyncio.sleep(6 if rtype=='api' else (random.randint(9,10) if rtype=='request' else random.randint(3,9)))
                except Exception as e: fail+=1; errs.append(f"{sf}/{link}: {e}")
                finally:
                    if cl: await cl.disconnect()
        except Exception as e: fail+=1; errs.append(f"{link}: {e}")
    msg=f"Post report completed\nPosts: {len(st['post_links'])}\nIDs: {', '.join(map(str,cids)) or 'Unknown'}\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Report post",st['post_links'],None,msg)
async def do_manual(event,st):
    rk=st['reason_key']; reason=RR[rk][1]; sess=st['sessions'][:st['count']]; ok,fail,errs,tid=0,0,[],None
    for sf in sess:
        sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
        try:
            cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
            ent=await cl.get_entity(st['target']); tid=ent.id
            await cl(ReportPeerRequest(peer=ent,reason=reason,message=st['custom_text'])); ok+=1; await asyncio.sleep(120)
        except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
        finally:
            if cl: await cl.disconnect()
    MANUAL_DATES[event.sender_id]=date.today(); save_data()
    msg=f"Manual report completed\nTarget: {st['target']} (ID: {tid or 'Unknown'})\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Manual report",st['target'],tid,msg)
async def do_noto(event,st):
    sess=st['sessions'][:st['count']]; ok,fail,errs=0,0,[]
    for sf in sess:
        sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
        try:
            cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
            await cl.send_message('notoscam',st['message']); ok+=1; await asyncio.sleep(4)
        except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
        finally:
            if cl: await cl.disconnect()
    msg=f"Notoscam completed\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Send to @notoscam",None,None,msg)
async def do_block(event,st):
    sess=st['sessions'][:st['count']]; ok,fail,errs,tid=0,0,[],None
    for sf in sess:
        sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
        try:
            cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
            ent=await cl.get_entity(st['username']); tid=ent.id
            await cl(BlockRequest(id=ent)); ok+=1; await asyncio.sleep(4)
        except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
        finally:
            if cl: await cl.disconnect()
    msg=f"Block completed\nTarget: {st['username']} (ID: {tid or 'Unknown'})\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Block user",st['username'],tid,msg)
async def do_react(event,st):
    sess=st['sessions'][:st['count']]; react=st['reaction']; ok,fail,errs,cid=0,0,[],None
    try:
        parts=st['post_link'].replace("https://t.me/","").replace("t.me/","").split("/"); ch,mid=parts[0],int(parts[1])
        for sf in sess:
            sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
            try:
                cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
                ent=await cl.get_entity("@"+ch if not ch.startswith("@") else ch); cid=ent.id
                if not await join_ch(cl,ent,sf): fail+=1; continue
                sel=RO[react][0] if react!='random' else random.choice([v[0] for v in RO.values() if v[0] is not None])
                await cl(SendReactionRequest(peer=ent,msg_id=mid,reaction=[sel])); ok+=1; await asyncio.sleep(4)
            except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
            finally:
                if cl: await cl.disconnect()
    except Exception as e: fail+=1; errs.append(str(e))
    msg=f"Reaction completed\nPost: {st['post_link']}\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Reaction",st['post_link'],cid,msg)
async def do_startbot(event,st):
    sess=st['sessions'][:st['count']]; ok,fail,errs,tid=0,0,[],None
    for sf in sess:
        sh=sf in os.listdir(SH_DIR); path=os.path.join(SH_DIR if sh else S_DIR,sf); cl=None
        try:
            cl=TelegramClient(StringSession(open(path).read()),API_ID,API_HASH); await cl.start()
            t=st['target'].replace("https://t.me/","").replace("t.me/","") if not st['target'].startswith("@") else st['target']
            ent=await cl.get_entity(t); tid=ent.id
            await cl.send_message(ent,"/start"); ok+=1; await asyncio.sleep(4)
        except Exception as e: fail+=1; errs.append(f"{sf}: {e}")
        finally:
            if cl: await cl.disconnect()
    msg=f"Start bot completed\nTarget: {st['target']} (ID: {tid or 'Unknown'})\nSuccess: {ok}\nFailed: {fail}"
    if errs: msg+="\n\nErrors:\n"+"\n".join(f"- {x}" for x in errs)
    await event.reply(msg); await send_grp("Start bot",st['target'],tid,msg)
async def message_handler(event):
    uid=event.sender_id; now=datetime.now(pytz.timezone('Asia/Tehran'))
    if uid!=OWNER_ID and (uid not in ADMINS or ADMINS[uid]['expires']<now):
        await event.reply("Contact @OWNERZONlX to subscribe."); return
    st=USER_STATE.get(uid,{})
    if not await proc_op(uid,'message',event,st): return
    try:
        step=st.get('step'); text=event.text.strip() if event.text else ""
        if step=='admin_id':
            try:
                st['admin_id']=int(text); st['step']='admin_duration'
                await event.reply("Select duration:",buttons=kb([[mk("1 hour",'hour','primary',EM['hour'])],[mk("1 week",'week','success',EM['week'])],[mk("20 days",'20days','primary',EM['days'])],[mk("30 days",'30days','success',EM['days'])],[mk("3 months",'3months','warning',EM['months'])] ]))
            except ValueError: await event.reply("Invalid ID:")
            return
        if step=='remove_admin_id':
            try:
                aid=int(text); ADMINS.pop(aid,None); save_data(); await event.reply(f"Admin {aid} removed."); USER_STATE.pop(uid,None)
            except ValueError: await event.reply("Invalid ID:")
            return
        if step=='remove_subscription_id':
            try:
                aid=int(text); ADMINS.pop(aid,None); save_data(); await event.reply(f"Sub {aid} removed."); USER_STATE.pop(uid,None)
            except ValueError: await event.reply("Invalid ID:")
            return
        if step in ['phone','shared_phone']:
            if not text.startswith('+') or len(text)<8: await event.reply("Enter valid phone starting with +:"); return
            st['phone']=text; cl=TelegramClient(StringSession(),API_ID,API_HASH); await cl.connect()
            try:
                await cl.send_code_request(text); st['client']=cl; st['step']='code' if step=='phone' else 'shared_code'
                await event.reply("Code sent. Enter code:")
            except Exception as e: await event.reply(f"Error: {e}"); await cl.disconnect(); USER_STATE.pop(uid,None)
            return
        if step in ['code','shared_code']:
            cl,ph=st.get('client'),st.get('phone')
            if not cl or not ph or len(text)<4: await event.reply("Invalid code:"); return
            try:
                await cl.sign_in(ph,text); save_sess(uid,ph,cl.session.save(),step=='shared_code')
                await event.reply("Account added successfully."); await cl.disconnect(); USER_STATE.pop(uid,None)
            except errors.SessionPasswordNeededError:
                st['step']='password' if step=='code' else 'shared_password'; await event.reply("Enter 2FA password:")
            except Exception as e: await event.reply(f"Error: {e}"); await cl.disconnect(); USER_STATE.pop(uid,None)
            return
        if step in ['password','shared_password']:
            cl=st.get('client')
            if not cl or not text: await event.reply("Error:"); USER_STATE.pop(uid,None); return
            try:
                await cl.sign_in(password=text); save_sess(uid,st['phone'],cl.session.save(),step=='shared_password')
                await event.reply("Account added."); await cl.disconnect(); USER_STATE.pop(uid,None)
            except Exception as e: await event.reply(f"Wrong password: {e}")
            return
        if step=='delete_phone':
            if not text.startswith('+'): await event.reply("Phone must start with +:"); return
            found=False
            for d in [S_DIR,SH_DIR]:
                for f in os.listdir(d):
                    if f.endswith(text+".session") or f.startswith(f"{uid}_{text}"):
                        os.remove(os.path.join(d,f)); found=True
            del_sess_db(uid,text); await event.reply(f"Deleted {text}." if found else f"Not found {text}.")
            USER_STATE.pop(uid,None); return
        if step=='startbot_target':
            st['target']=text; st['step']='startbot_count'
            await event.reply(f"You have {len(st.get('sessions',[]))} accounts. How many?"); return
        if step=='startbot_count':
            try:
                c=int(text)
                if 1<=c<=len(st['sessions']): st['count']=c; await event.reply("Starting..."); await do_startbot(event,st); USER_STATE.pop(uid,None)
                else: await event.reply("Invalid number:")
            except ValueError: await event.reply("Enter number:")
            return
        if step=='select_count':
            try:
                c=int(text); sess=st.get('sessions',[])
                if 1<=c<=len(sess):
                    st['count']=c; t=st.get('type')
                    if t=='report': st['step']='target_link'; await event.reply("Enter channel @ or link:")
                    elif t=='report_post': st['step']='report_post_link'; await event.reply("Enter 1-6 post links (one per line):")
                    elif t=='report_profile': st['step']='report_profile_username'; await event.reply("Enter target @username:")
                    elif t=='report_bot': st['step']='report_bot_target'; await event.reply("Enter bot @ or link:")
                    elif t=='report_account': st['step']='report_account_target'; await event.reply("Enter target @username:")
                    elif t=='manual_report':
                        if uid in MANUAL_DATES and MANUAL_DATES[uid]==date.today(): await event.reply("Manual report once per day."); USER_STATE.pop(uid,None); return
                        st['step']='manual_report_target'; await event.reply("Enter target @username:")
                    elif t=='notoscam': st['step']='enter_message'; await event.reply("Enter message for @notoscam:")
                    elif t=='blackuser': st['step']='enter_username'; await event.reply("Enter @username to block:")
                    elif t=='reaction': st['step']='post_link'; await event.reply("Enter post link (t.me/channel/123):")
                else: await event.reply(f"Enter 1-{len(sess)}:")
            except ValueError: await event.reply("Enter number:")
            return
        if step in ['target_link','report_profile_username','report_bot_target','report_account_target','manual_report_target']:
            if step=='target_link' and not (text.startswith("@") or "t.me/" in text): await event.reply("Enter valid @ or link:"); return
            if step in ['report_profile_username','report_account_target','manual_report_target'] and not text.startswith("@"): await event.reply("Must start with @:"); return
            if step=='report_bot_target' and not (text.startswith("@") or "t.me/" in text): await event.reply("Enter valid bot @ or link:"); return
            if step=='manual_report_target': st['target']=text; st['step']='manual_reason'; await event.reply("Select reason:",buttons=reason_kb())
            else: st['username' if step=='report_profile_username' else 'target']=text; st['step']='reason'; await event.reply("Select reason:",buttons=reason_kb())
            return
        if step=='report_post_link':
            links=[l.strip() for l in text.split('\n') if l.strip()]
            if not links or len(links)>6 or any("t.me/" not in l for l in links): await event.reply("Enter 1 to 6 t.me links:"); return
            st['post_links']=links; st['step']='reason'; await event.reply("Select reason:",buttons=reason_kb()); return
        if step=='count_per_account':
            try:
                cpa=int(text)
                if 1<=cpa<=50: st['count_per_account']=cpa; st['step']='select_report_type'; await event.reply("Select type:",buttons=type_kb())
                else: await event.reply("Enter 1-50:")
            except ValueError: await event.reply("Enter 1-50:")
            return
        if step in ['custom_reason','custom_reasons']:
            rk=st['reason_key']
            if step=='custom_reason':
                st['custom_reason']=random.choice(SCAM) if (text=='/skip' and rk=='9') else (RR[rk][2] if text=='/skip' else text)
            else:
                cs=[m.strip() for m in text.split('\n') if m.strip()]
                if text=='/skip': cs=SCAM if rk=='9' else [RR[rk][2]]*4
                elif len(cs)<4: await event.reply("At least 4 lines:"); return
                st['custom_reasons']=cs
            t=st.get('type')
            if t=='report_post': await event.reply("Reporting posts..."); await do_rpost(event,st)
            elif t=='report_profile': await event.reply("Reporting profile..."); await do_peer(event,st,st['username'],"Report profile")
            elif t=='report_bot': await event.reply("Reporting bot..."); await do_peer(event,st,st['target'],"Report bot")
            elif t=='report_account': await event.reply("Reporting account..."); await do_peer(event,st,st['target'],"Report account")
            else: await event.reply("Reporting..."); await do_peer(event,st,st['target'],"Report channel/group",need_join=True)
            USER_STATE.pop(uid,None); return
        if step=='manual_text':
            if text.count('\n')<3: await event.reply("At least 4 lines:"); return
            st['custom_text']=event.text; await event.reply("Manual report started..."); await do_manual(event,st); USER_STATE.pop(uid,None); return
        if step=='enter_message':
            if not text: await event.reply("Empty:"); return
            st['message']=text; await event.reply("Sending..."); await do_noto(event,st); USER_STATE.pop(uid,None); return
        if step=='enter_username':
            if not text.startswith("@") or len(text)<2: await event.reply("Invalid @username:"); return
            st['username']=text; await event.reply("Blocking..."); await do_block(event,st); USER_STATE.pop(uid,None); return
        if step=='post_link':
            if "t.me/" not in text: await event.reply("Enter t.me link:"); return
            st['post_link']=text; st['step']='select_reaction'; await event.reply("Select reaction:",buttons=react_kb()); return
    finally:
        await rel_op()
async def callback_handler(event):
    uid=event.sender_id; data=event.data.decode('utf-8'); now=datetime.now(pytz.timezone('Asia/Tehran'))
    if uid!=OWNER_ID and (uid not in ADMINS or ADMINS[uid]['expires']<now):
        await event.answer("Contact @OWNERZONlX to subscribe.",alert=True); return
    st=USER_STATE.get(uid,{})
    if not await proc_op(uid,'callback',event,st): return
    try:
        if data=='admin_panel' and uid==OWNER_ID:
            await event.reply("Admin panel:",buttons=kb([[mk("Add admin",'addadmin','success',EM['add'])],[mk("List admins",'listadmin','primary',EM['list'])],[mk("Remove admin",'remove_admin','danger',EM['remove'])],[mk("Remove subscription",'remove_subscription','danger',EM['subscription'])] ]))
        elif data=='addadmin' and uid==OWNER_ID:
            if len(ADMINS)>=5: await event.reply("Max 5 admins.")
            else: USER_STATE[uid]={'step':'admin_id'}; await event.reply("Enter user ID:")
        elif data=='remove_admin' and uid==OWNER_ID: USER_STATE[uid]={'step':'remove_admin_id'}; await event.reply("Enter admin ID:")
        elif data=='remove_subscription' and uid==OWNER_ID: USER_STATE[uid]={'step':'remove_subscription_id'}; await event.reply("Enter user ID:")
        elif data=='listadmin' and uid==OWNER_ID:
            await event.reply("Admins:\n"+"\n".join(f"ID {a} - {v['expires'].strftime('%Y-%m-%d %H:%M')}" for a,v in ADMINS.items()) if ADMINS else "No admins.")
        elif data=='subscription_time':
            if uid==OWNER_ID: await event.reply("Owner!")
            else:
                exp=ADMINS[uid]['expires']; await event.reply(f"Expires: {exp.strftime('%Y-%m-%d %H:%M:%S')}\nDays left: {(exp-now).days}")
        elif data=='listsharedaccount':
            s=[f for f in os.listdir(SH_DIR) if f.endswith(".session")]
            await event.reply("No shared." if not s else "Shared:\n"+"\n".join(f"- {x.replace('.session','')}" for x in s))
        elif data in ['addaccount','addsharedaccount','deleteaccount']:
            if data=='addsharedaccount' and uid!=OWNER_ID: await event.answer("Owner only!",alert=True); return
            USER_STATE[uid]={'step':'shared_phone' if data=='addsharedaccount' else ('delete_phone' if data=='deleteaccount' else 'phone')}
            await event.reply("Enter phone (with +):")
        elif data=='listaccount':
            s=get_sessions(uid); await event.reply("None." if not s else f"Accounts ({len(s)}):\n"+"\n".join(f"- {x}" for x in s))
        elif data in ['report','report_post','report_profile','report_bot','report_account','manual_report','notoreport','blackuser','reaction','startbot']:
            s=get_sessions(uid)
            if not s: await event.reply("No active accounts."); return
            tmap={'report':'report','report_post':'report_post','report_profile':'report_profile','report_bot':'report_bot','report_account':'report_account','manual_report':'manual_report','notoreport':'notoscam','blackuser':'blackuser','reaction':'reaction','startbot':'startbot'}
            if data in ['report','report_post','report_profile','report_bot','report_account']:
                p=await check_pen(uid,now)
                if p: await event.reply(p)
            if data=='startbot': USER_STATE[uid]={'step':'startbot_target','sessions':s,'type':'startbot'}; await event.reply("Enter bot @username or link:")
            else: USER_STATE[uid]={'step':'select_count','sessions':s,'type':tmap[data]}; await event.reply(f"You have {len(s)} accounts. How many?")
        elif st.get('step')=='admin_duration':
            deltas={'hour':timedelta(hours=1),'week':timedelta(days=7),'20days':timedelta(days=20),'30days':timedelta(days=30),'3months':timedelta(days=90)}
            aid=st.get('admin_id')
            if data in deltas and aid: ADMINS[aid]={'expires':now+deltas[data],'activated':now}; save_data(); await event.reply(f"Admin {aid} added."); USER_STATE.pop(uid,None)
            else: await event.answer("Invalid!",alert=True)
        elif st.get('step')=='reason' and data in RR: st['reason_key']=data; st['step']='count_per_account'; await event.edit("Reports per account (1-50):")
        elif st.get('step')=='manual_reason' and data in RR: st['reason_key']=data; st['step']='manual_text'; await event.edit("Custom report message (min 4 lines):")
        elif st.get('step')=='select_report_type' and data in RT:
            st['report_type']=data; st['step']='custom_reasons' if data=='manual' else 'custom_reason'; await event.edit("Enter custom messages (or /skip):")
        elif st.get('step')=='select_reaction' and (data in RO or data=='random'):
            st['reaction']=data; await event.reply("Sending reaction..."); await do_react(event,st); USER_STATE.pop(uid,None)
        else: await event.answer("Invalid!",alert=True)
    finally: await rel_op()
async def main():
    global bot
    init_db(); load_data(); sync_sess()
    if os.path.exists(B_SESS+".session"): os.remove(B_SESS+".session")
    bot=TelegramClient(B_SESS,API_ID,API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    logging.info("Bot started successfully")
    bot.add_event_handler(start_handler,events.NewMessage(pattern=r'/start(?:\s+(\d+))?'))
    bot.add_event_handler(message_handler,events.NewMessage())
    bot.add_event_handler(callback_handler,events.CallbackQuery())
    await bot.run_until_disconnected()
if __name__=='__main__':
    asyncio.run(main())