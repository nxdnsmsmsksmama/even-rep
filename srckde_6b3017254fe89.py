import os
import asyncio
import random
from datetime import datetime, timedelta, date
import pytz
import logging
import json
import psycopg2
from psycopg2.extras import Json
from telethon import TelegramClient, events, Button, errors
from telethon.sessions import StringSession
from telethon.tl.functions.account import ReportPeerRequest
from telethon.tl.functions.channels import JoinChannelRequest
from telethon.tl.functions.contacts import BlockRequest
from telethon.tl.functions.messages import SendReactionRequest
from telethon.tl.types import (
    InputReportReasonSpam,
    InputReportReasonViolence,
    InputReportReasonPornography,
    InputReportReasonFake,
    InputReportReasonChildAbuse,
    InputReportReasonCopyright,
    InputReportReasonPersonalDetails,
    InputReportReasonOther,
    ReactionEmoji,
    KeyboardButtonCallback,
    KeyboardButtonUrl,
    KeyboardButtonStyle
)

# ============================================
# Configuration from Environment Variables
# ============================================
API_ID = int(os.environ["API_ID"])
API_HASH = os.environ["API_HASH"]
BOT_TOKEN = os.environ["BOT_TOKEN"]
OWNER_ID = int(os.environ["OWNER_ID"])
REPORT_GROUP = os.environ.get("REPORT_GROUP", "-1002954867393")

DATABASE_URL = os.environ.get("DATABASE_URL")
if DATABASE_URL and DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)
DB_ENABLED = bool(DATABASE_URL)

DATA_DIR = os.environ.get("DATA_DIR", "/app/data")
os.makedirs(DATA_DIR, exist_ok=True)

SESSIONS_DIR = os.path.join(DATA_DIR, "Samsung Galaxy M31")
SHARED_SESSIONS_DIR = os.path.join(DATA_DIR, "Shared_Sessions")
os.makedirs(SESSIONS_DIR, exist_ok=True)
os.makedirs(SHARED_SESSIONS_DIR, exist_ok=True)

DATA_FILE = os.path.join(DATA_DIR, "data.json")
BOT_SESSION = os.path.join(DATA_DIR, "bot_session")
LOG_FILE = os.path.join(DATA_DIR, "bot.log")

# Set up logging
logging.basicConfig(
    filename=LOG_FILE,
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))
logging.getLogger().addHandler(console_handler)

PREMIUM_EMOJIS = {
    'star': '6219796119933683821',
    'fire': '6136464120779638846',
    'like': '6298747815086524010',
    'dislike': '6298675732650395252',
    'heart': '6255963511252322252',
    'crown': '6298670698948724690',
    'rocket': '6298555228752971886',
    'check': '6222247670086371092',
    'warning': '6222247670086371092',
    'info': '6296514655430903710',
    'gear': '6219549292458150316',
    'trash': '6296140830067395531',
    'add': '6255593645848660539',
    'list': '6298670698948724690',
    'report': '6222247670086371092',
    'profile': '6298747815086524010',
    'bot': '6104631352190043951',
    'account': '5453969572354878612',
    'manual': '6298299463450494630',
    'send': '6219796119933683821',
    'block': '6219796119933683821',
    'reaction': '6219796119933683821',
    'start': '6219796119933683821',
    'time': '6219796119933683821',
    'admin': '6298555228752971886',
    'remove': '6219796119933683821',
    'subscription': '6219796119933683821',
    'hour': '6219796119933683821',
    'week': '6219796119933683821',
    'days': '6219796119933683821',
    'months': '6219796119933683821',
    'lock': '6219796119933683821',
    'user': '6219796119933683821',
    'group': '6219796119933683821',
    'channel': '6219796119933683821',
    'link': '6219796119933683821',
    'post': '6219796119933683821',
    'message': '6219796119933683821',
    'phone': '6219796119933683821',
    'code': '6219796119933683821',
    'password': '6219796119933683821',
    'error': '6219796119933683821',
    'success': '6219796119933683821',
}

# Data storage
ADMINS = {}
REFERRALS = {}
REPORT_HISTORY = {}
USER_STATE = {}
OPERATION_QUEUE = asyncio.Queue()
CURRENT_OPERATION = None
REMINDER_TASKS = {}
MANUAL_REPORT_DATES = {}

report_reasons = {
    '1': ('Spam', InputReportReasonSpam(), 'This content is spam'),
    '2': ('Fake', InputReportReasonFake(), 'This content is fake'),
    '3': ('Violence', InputReportReasonViolence(), 'This content contains violence'),
    '4': ('Adult Content', InputReportReasonPornography(), 'This content contains adult material'),
    '5': ('Child Abuse', InputReportReasonChildAbuse(), 'This content involves child abuse'),
    '6': ('Copyright', InputReportReasonCopyright(), 'This content violates copyright'),
    '7': ('Personal Details', InputReportReasonPersonalDetails(), 'This content exposes personal details'),
    '8': ('Other', InputReportReasonOther(), 'Reported by bot - other reason'),
    '9': ('Scam', InputReportReasonFake(), 'This channel/post/user is a scam')
}

scam_messages = [
    "This user is running a fraudulent scheme, promising fake investments.",
    "Scam alert: This channel is promoting phony crypto giveaways.",
    "This post is a clear phishing attempt to steal personal information.",
    "Fake account impersonating a legitimate business for scams.",
    "This bot is designed to trick users into sending money.",
    "Channel spreading misleading information for financial gain.",
    "User engaging in pyramid schemes and false promises.",
    "Post contains links to scam websites stealing credentials.",
    "This profile is fake and used for romance scams.",
    "Scam operation targeting vulnerable users with fake offers.",
    "Channel promoting non-existent products with fake reviews.",
    "User pretending to be support staff to extract funds.",
    "This is a pump-and-dump crypto scam group.",
    "Fake lottery winnings scam being run here.",
    "Post is part of a larger fraud network.",
    "This account is scamming people with fake job offers.",
    "Channel full of deceptive ads leading to malware.",
    "User soliciting funds under false pretenses.",
    "This is a classic advance-fee scam.",
    "Fake charity appeals to defraud donors.",
    "Post promoting scam investment platforms.",
    "This bot is harvesting data for fraudulent purposes.",
    "Channel impersonating official entities for scams.",
    "User running fake giveaway contests.",
    "This profile is involved in identity theft scams.",
    "Scam alerts: Fake tech support services.",
    "Post contains fraudulent loan offers.",
    "This is a romance scam profile with fake photos.",
    "Channel spreading scam virus warnings.",
    "User promising unrealistic returns on investments.",
    "Fake e-commerce deals leading to no delivery.",
    "This bot is a scam for premium subscriptions.",
    "Post is bait for phishing emails.",
    "Channel running fake survey rewards.",
    "User scamming with counterfeit goods sales.",
    "This is a fake inheritance scam message.",
    "Profile used for blackmail scams.",
    "Scam group for fake stock tips.",
    "Post promoting pyramid MLM schemes.",
    "This account is fake and scamming followers.",
    "Channel with deceptive binary options trading.",
    "User running fake crowdfunding campaigns.",
    "This bot tricks users into fake payments.",
    "Post is part of a scam affiliate network.",
    "Fake travel deals scamming bookings.",
    "This profile is a scam for dating sites.",
    "Channel promoting fake health products.",
    "User scamming with fake legal services.",
    "This is a fake prize claim scam.",
    "Post contains scam rental listings.",
    "Bot designed for fake ticket sales.",
    "Channel running fake education courses.",
    "User impersonating celebrities for scams.",
    "This account is scamming with fake insurance.",
    "Profile for fake real estate deals.",
    "Scam post about fake debt relief.",
    "This bot is a scam for virtual goods.",
    "Channel with fake automotive sales.",
    "User running pet adoption scams.",
    "This is a fake art investment scam."
]

reaction_options = {
    '1': (ReactionEmoji(emoticon='🤬'), 'Angry'),
    '2': (ReactionEmoji(emoticon='😡'), 'Mad'),
    '3': (ReactionEmoji(emoticon='👎'), 'Dislike'),
    '4': (ReactionEmoji(emoticon='🤮'), 'Vomit'),
    '5': (ReactionEmoji(emoticon='🖕'), 'Middle Finger'),
    '6': (ReactionEmoji(emoticon='😢'), 'Sad'),
    '7': (ReactionEmoji(emoticon='💔'), 'Broken Heart'),
    '8': (ReactionEmoji(emoticon='💩'), 'Poop'),
    'random': (None, 'Random')
}

report_types = {
    'api': {'name': 'API Report', 'delay': 6, 'desc': 'API Report'},
    'request': {'name': 'Request Report', 'delay': (9, 10), 'desc': 'Request Report'},
    'manual': {'name': 'Manual Report', 'delay': (3, 9), 'desc': 'Manual Report'}
}


# ============================================
# Database helpers
# ============================================
def get_db_conn():
    return psycopg2.connect(DATABASE_URL)


def init_db():
    if not DB_ENABLED:
        logging.warning("DATABASE_URL not set; using local JSON storage.")
        return
    conn = get_db_conn()
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS bot_state (
                id INTEGER PRIMARY KEY,
                data JSONB
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS bot_sessions (
                user_id BIGINT,
                phone TEXT,
                session_str TEXT,
                is_shared BOOLEAN,
                PRIMARY KEY (user_id, phone, is_shared)
            );
        """)
        conn.commit()
        cur.close()
        logging.info("Database tables ensured.")
    finally:
        conn.close()


def save_session_to_db(user_id, phone, session_str, shared=False):
    if not DB_ENABLED:
        return
    conn = get_db_conn()
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO bot_sessions (user_id, phone, session_str, is_shared)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (user_id, phone, is_shared)
            DO UPDATE SET session_str = EXCLUDED.session_str;
        """, (user_id, phone, session_str, shared))
        conn.commit()
        cur.close()
    finally:
        conn.close()


def delete_session_from_db(user_id, phone):
    if not DB_ENABLED:
        return
    conn = get_db_conn()
    try:
        cur = conn.cursor()
        cur.execute("""
            DELETE FROM bot_sessions
            WHERE phone = %s AND (user_id = %s OR is_shared = TRUE);
        """, (phone, user_id))
        conn.commit()
        cur.close()
    finally:
        conn.close()


def sync_sessions_from_db():
    if not DB_ENABLED:
        return
    conn = get_db_conn()
    try:
        cur = conn.cursor()
        cur.execute("SELECT user_id, phone, session_str, is_shared FROM bot_sessions;")
        rows = cur.fetchall()
        for user_id, phone, session_str, is_shared in rows:
            dir_path = SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR
            prefix = "" if is_shared else f"{user_id}_"
            path = os.path.join(dir_path, f"{prefix}{phone}.session")
            with open(path, "w") as f:
                f.write(session_str)
        cur.close()
        logging.info(f"Synced {len(rows)} sessions from database.")
    finally:
        conn.close()


def save_data():
    data_to_save = {
        'admins': {str(k): {'expires': v['expires'].isoformat(), 'activated': v['activated'].isoformat()} for k, v in ADMINS.items()},
        'referrals': {str(k): v for k, v in REFERRALS.items()},
        'report_history': {str(k): [t.isoformat() for t in v] for k, v in REPORT_HISTORY.items()},
        'manual_report_dates': {str(k): v.isoformat() for k, v in MANUAL_REPORT_DATES.items()}
    }
    if DB_ENABLED:
        conn = get_db_conn()
        try:
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO bot_state (id, data) VALUES (1, %s)
                ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data;
            """, (Json(data_to_save),))
            conn.commit()
            cur.close()
        finally:
            conn.close()
    else:
        with open(DATA_FILE, 'w') as f:
            json.dump(data_to_save, f)


def load_data():
    global ADMINS, REFERRALS, REPORT_HISTORY, MANUAL_REPORT_DATES
    try:
        if DB_ENABLED:
            conn = get_db_conn()
            try:
                cur = conn.cursor()
                cur.execute("SELECT data FROM bot_state WHERE id = 1;")
                row = cur.fetchone()
                cur.close()
            finally:
                conn.close()
            if not row or not row[0]:
                ADMINS = {}
                REFERRALS = {}
                REPORT_HISTORY = {}
                MANUAL_REPORT_DATES = {}
                return
            data = json.loads(row[0]) if isinstance(row[0], str) else row[0]
        else:
            with open(DATA_FILE, 'r') as f:
                data = json.load(f)
        ADMINS = {int(k): {'expires': datetime.fromisoformat(v['expires']), 'activated': datetime.fromisoformat(v['activated'])} for k, v in data.get('admins', {}).items()}
        REFERRALS = {int(k): v for k, v in data.get('referrals', {}).items()}
        REPORT_HISTORY = {int(k): [datetime.fromisoformat(t) for t in v] for k, v in data.get('report_history', {}).items()}
        MANUAL_REPORT_DATES = {int(k): datetime.fromisoformat(v).date() for k, v in data.get('manual_report_dates', {}).items()}
    except (FileNotFoundError, psycopg2.Error, json.JSONDecodeError, ValueError) as e:
        logging.warning(f"Load data failed or empty: {e}")
        ADMINS = {}
        REFERRALS = {}
        REPORT_HISTORY = {}
        MANUAL_REPORT_DATES = {}


def get_user_sessions(user_id):
    user_sessions = [f for f in os.listdir(SESSIONS_DIR) if f.startswith(f"{user_id}_") and f.endswith(".session")]
    shared_sessions = [f for f in os.listdir(SHARED_SESSIONS_DIR) if f.endswith(".session")]
    return user_sessions + shared_sessions


def save_session_string(user_id, phone, session_str, shared=False):
    dir_path = SHARED_SESSIONS_DIR if shared else SESSIONS_DIR
    prefix = "" if shared else f"{user_id}_"
    path = os.path.join(dir_path, f"{prefix}{phone}.session")
    with open(path, "w") as f:
        f.write(session_str)
    save_session_to_db(user_id, phone, session_str, shared=shared)
    logging.info(f"Session saved for {phone} {'(shared)' if shared else ''}")


async def check_account_status(session_file, is_shared=False):
    dir_path = SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR
    path = os.path.join(dir_path, session_file)
    try:
        with open(path, 'r') as f:
            session_str = f.read()
        client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
        await client.start()
        try:
            me = await client.get_me()
            await client.disconnect()
            return f"Active (ID: {me.id})"
        except errors.FloodWaitError as e:
            await client.disconnect()
            return f"Flood wait ({e.seconds} seconds)"
        except errors.SessionPasswordNeededError:
            await client.disconnect()
            return "Two-step verification required"
        except errors.AuthKeyDuplicatedError:
            await client.disconnect()
            return "Banned"
        except Exception as e:
            logging.error(f"Error checking account status for {session_file}: {str(e)}")
            await client.disconnect()
            return f"Error: {str(e)}"
    except Exception as e:
        logging.error(f"Error reading session file {session_file}: {str(e)}")
        return f"Error: {str(e)}"


def is_rest_time():
    return False


def estimate_completion_time(num_accounts, reports_per_account, delay=4):
    total_seconds = num_accounts * reports_per_account * delay
    tehran_tz = pytz.timezone('Asia/Tehran')
    now = datetime.now(tehran_tz)
    estimated_time = now + timedelta(seconds=total_seconds)
    return estimated_time.strftime('%Y-%m-%d %H:%M:%S')


async def check_report_penalty(user_id, current_time):
    if user_id not in REPORT_HISTORY:
        REPORT_HISTORY[user_id] = []
    REPORT_HISTORY[user_id].append(current_time)
    REPORT_HISTORY[user_id] = [t for t in REPORT_HISTORY[user_id] if current_time - t <= timedelta(hours=1)]
    if len(REPORT_HISTORY[user_id]) >= 3 and user_id in ADMINS:
        ADMINS[user_id]['expires'] -= timedelta(hours=15)
        save_data()
        logging.info(f"Penalty applied for user {user_id}: 15 hours deducted")
        return (
            f"Penalty: Due to {len(REPORT_HISTORY[user_id])} consecutive reports, "
            f"15 hours have been deducted from your subscription.\n"
            f"New expiration: {ADMINS[user_id]['expires'].strftime('%Y-%m-%d %H:%M:%S')}"
        )
    return None


async def can_use_manual_report(user_id):
    today = date.today()
    return user_id not in MANUAL_REPORT_DATES or MANUAL_REPORT_DATES[user_id] != today


async def send_to_report_group(bot, operation_type, target, target_id, result_msg):
    try:
        target_id_str = f" (ID: {target_id})" if target_id else " (ID: Unknown)"
        if operation_type == "Report post":
            target_str = f"Multiple posts" if isinstance(target, list) else "Post"
        else:
            target_str = target if target else "Unknown"
        await bot.send_message(
            REPORT_GROUP,
            f"Operation report: {operation_type}\n"
            f"Target: {target_str}{target_id_str}\n"
            f"Result:\n{result_msg}"
        )
        logging.info(f"Report sent to group {REPORT_GROUP} for operation {operation_type}, target: {target_str}")
    except errors.ChatAdminRequiredError:
        logging.error(f"Bot is not admin in report group {REPORT_GROUP}")
    except Exception as e:
        logging.error(f"Error sending to report group {REPORT_GROUP}: {str(e)}")


async def remind_user(bot, user_id, event):
    await asyncio.sleep(120)
    if user_id in USER_STATE and USER_STATE[user_id].get('queued', False):
        try:
            await event.reply("کجایی؟ نکنه خوابت برده؟ بیا ریپورتتو بزن دیگه!")
            logging.info(f"Reminder sent to user {user_id}")
        except Exception as e:
            logging.error(f"Error sending reminder to user {user_id}: {str(e)}")
    REMINDER_TASKS.pop(user_id, None)


async def process_operation(user_id, operation_type, event, state=None):
    global CURRENT_OPERATION
    if CURRENT_OPERATION and CURRENT_OPERATION != user_id:
        if operation_type in ['report', 'report_post', 'report_profile', 'report_bot', 'report_account', 'manual_report']:
            await event.reply("یک نفر دیگر در حال ریپورت است. لطفاً صبر کنید تا عملیاتش تمام شود.")
            state['queued'] = True
            await OPERATION_QUEUE.put((user_id, operation_type, event, state))
            REMINDER_TASKS[user_id] = asyncio.create_task(remind_user(event.client, user_id, event))
            return False
        else:
            await event.reply("Please wait until the current operation is complete.")
            await OPERATION_QUEUE.put((user_id, operation_type, event, state))
            return False
    CURRENT_OPERATION = user_id
    return True


async def release_operation():
    global CURRENT_OPERATION
    CURRENT_OPERATION = None
    if not OPERATION_QUEUE.empty():
        next_op = await OPERATION_QUEUE.get()
        user_id, operation_type, event, state = next_op
        if user_id in REMINDER_TASKS:
            REMINDER_TASKS[user_id].cancel()
            REMINDER_TASKS.pop(user_id, None)
        state['queued'] = False
        if operation_type == 'message':
            await message_handler(event)
        elif operation_type == 'callback':
            await callback_handler(event)
        OPERATION_QUEUE.task_done()


async def join_channel(client, entity, session_file):
    try:
        await client(JoinChannelRequest(entity))
        logging.info(f"Successfully joined channel for {session_file}")
        return True
    except errors.UserAlreadyParticipantError:
        logging.info(f"Already a participant in channel for {session_file}")
        return True
    except errors.FloodWaitError as e:
        logging.error(f"Flood wait error joining channel for {session_file}: {e.seconds} seconds")
        return False
    except errors.ChannelPrivateError:
        logging.error(f"Channel is private for {session_file}")
        return False
    except Exception as e:
        logging.error(f"Error joining channel for {session_file}: {str(e)}")
        return False


async def main():
    init_db()
    load_data()
    sync_sessions_from_db()

    if os.path.exists(BOT_SESSION + ".session"):
        os.remove(BOT_SESSION + ".session")
    bot = TelegramClient(BOT_SESSION, API_ID, API_HASH)
    await bot.start(bot_token=BOT_TOKEN)
    logging.info("Bot started successfully")

    @bot.on(events.NewMessage(pattern=r'/start(?:\s+(\d+))?'))
    async def start_handler(event):
        user_id = event.sender_id
        referrer_id = event.pattern_match.group(1)
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if referrer_id and user_id != int(referrer_id):
            REFERRALS[user_id] = int(referrer_id)
            save_data()
            try:
                referrer = await bot.get_entity(int(referrer_id))
                await bot.send_message(referrer, f"New user with ID {user_id} registered via your link!")
            except Exception as e:
                logging.error(f"Error sending referral message: {str(e)}")
        if user_id == OWNER_ID or (user_id in ADMINS and ADMINS[user_id]['expires'] > current_time):
            buttons = [
                [
                    create_colored_inline_button("Add account", b'addaccount', 'primary', PREMIUM_EMOJIS['add']),
                    create_colored_inline_button("Delete account", b'deleteaccount', 'danger', PREMIUM_EMOJIS['trash'])
                ],
                [
                    create_colored_inline_button("List accounts", b'listaccount', 'success', PREMIUM_EMOJIS['list'])
                ],
                [
                    create_colored_inline_button("List shared accounts", b'listsharedaccount', 'primary', PREMIUM_EMOJIS['group']),
                    create_colored_inline_button("Report channel/group", b'report', 'danger', PREMIUM_EMOJIS['report'])
                ],
                [
                    create_colored_inline_button("Report post", b'report_post', 'danger', PREMIUM_EMOJIS['post'])
                ],
                [
                    create_colored_inline_button("Report profile", b'report_profile', 'danger', PREMIUM_EMOJIS['profile']),
                    create_colored_inline_button("Report bot", b'report_bot', 'danger', PREMIUM_EMOJIS['bot'])
                ],
                [
                    create_colored_inline_button("Report Account", b'report_account', 'danger', PREMIUM_EMOJIS['account'])
                ],
                [
                    create_colored_inline_button("Report Manual", b'manual_report', 'warning', PREMIUM_EMOJIS['manual']),
                    create_colored_inline_button("Send to notoscam", b'notoreport', 'primary', PREMIUM_EMOJIS['send'])
                ],
                [
                    create_colored_inline_button("Block user", b'blackuser', 'danger', PREMIUM_EMOJIS['block']),
                    create_colored_inline_button("Negative reaction", b'reaction', 'warning', PREMIUM_EMOJIS['reaction'])
                ],
                [
                    create_colored_inline_button("Start bot", b'startbot', 'success', PREMIUM_EMOJIS['start']),
                    create_colored_inline_button("Subscription status", b'subscription_time', 'primary', PREMIUM_EMOJIS['time'])
                ],
            ]
            if user_id == OWNER_ID:
                buttons.extend([
                    [
                        create_colored_inline_button("Add shared account", b'addsharedaccount', 'success', PREMIUM_EMOJIS['add']),
                        create_colored_inline_button("Admin panel", b'admin_panel', 'primary', PREMIUM_EMOJIS['admin'])
                    ],
                ])
            keyboard_rows = build_inline_keyboard(buttons)
            await event.reply(
                "Please select an option:",
                buttons=keyboard_rows,
                file="https://i.postimg.cc/9XwYfj8k/file-00000000f5148207b2408ebe7290a3fa.png"
            )
        else:
            await event.reply("Contact @OWNERZONlX to subscribe.")
            USER_STATE.pop(user_id, None)

    @bot.on(events.CallbackQuery(data=b'admin_panel'))
    async def admin_panel(event):
        user_id = event.sender_id
        if user_id != OWNER_ID:
            await event.answer("Only the bot owner can access the admin panel!", alert=True)
            return
        buttons = [
            [create_colored_inline_button("Add admin", b'addadmin', 'success', PREMIUM_EMOJIS['add'])],
            [create_colored_inline_button("List admins", b'listadmin', 'primary', PREMIUM_EMOJIS['list'])],
            [create_colored_inline_button("Remove admin", b'remove_admin', 'danger', PREMIUM_EMOJIS['remove'])],
            [create_colored_inline_button("Remove subscription", b'remove_subscription', 'danger', PREMIUM_EMOJIS['subscription'])],
        ]
        keyboard_rows = build_inline_keyboard(buttons)
        await event.reply("Admin panel\nSelect an option:", buttons=keyboard_rows)

    @bot.on(events.CallbackQuery(data=b'addadmin'))
    async def add_admin_start(event):
        user_id = event.sender_id
        if user_id != OWNER_ID:
            await event.answer("Only the owner can add admins!", alert=True)
            return
        if len(ADMINS) >= 5:
            await event.reply("Admin capacity is full (maximum 5 admins).")
            return
        USER_STATE[user_id] = {'step': 'admin_id'}
        await event.reply("Enter the user ID:")

    @bot.on(events.CallbackQuery(data=b'remove_admin'))
    async def remove_admin_start(event):
        user_id = event.sender_id
        if user_id != OWNER_ID:
            await event.answer("Only the owner can remove admins!", alert=True)
            return
        USER_STATE[user_id] = {'step': 'remove_admin_id'}
        await event.reply("Enter the admin ID to remove:")

    @bot.on(events.CallbackQuery(data=b'remove_subscription'))
    async def remove_subscription_start(event):
        user_id = event.sender_id
        if user_id != OWNER_ID:
            await event.answer("Only the owner can remove subscriptions!", alert=True)
            return
        USER_STATE[user_id] = {'step': 'remove_subscription_id'}
        await event.reply("Enter the user ID to remove subscription:")

    @bot.on(events.CallbackQuery(data=b'listadmin'))
    async def list_admin(event):
        user_id = event.sender_id
        if user_id != OWNER_ID:
            await event.answer("Only the owner can view the admin list!", alert=True)
            return
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if not ADMINS:
            await event.reply("No admins found.")
            return
        admin_list = []
        for admin_id, info in ADMINS.items():
            expires = info['expires']
            activated = info.get('activated', expires - timedelta(days=30))
            days_left = (expires - current_time).days
            status = "Active" if expires > current_time else "Expired"
            admin_list.append(
                f"ID {admin_id} - Activated: {activated.strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"Expires: {expires.strftime('%Y-%m-%d %H:%M:%S')} ({status}, {days_left} days left)"
            )
        await event.reply("List of admins:\n" + "\n".join(admin_list))

    @bot.on(events.CallbackQuery(data=b'listsharedaccount'))
    async def list_shared_account(event):
        user_id = event.sender_id
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if user_id != OWNER_ID and (user_id not in ADMINS or ADMINS[user_id]['expires'] < current_time):
            await event.answer("Contact @OWNERZONlX to subscribe.", alert=True)
            return
        sessions = [f for f in os.listdir(SHARED_SESSIONS_DIR) if f.endswith(".session")]
        if not sessions:
            await event.reply("No shared accounts found.")
            return
        accounts_info = []
        for session_file in sessions:
            status = await check_account_status(session_file, is_shared=True)
            accounts_info.append(f"- {status}")
        msg = f"List of shared accounts:\n" + "\n".join(accounts_info)
        await event.reply(msg)

    @bot.on(events.NewMessage)
    async def message_handler(event):
        user_id = event.sender_id
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if is_rest_time():
            await event.reply("Accounts are currently resting. Please try again later.")
            return
        if user_id != OWNER_ID and (user_id not in ADMINS or ADMINS[user_id]['expires'] < current_time):
            await event.reply("Contact @OWNERZONlX to subscribe.")
            return
        state = USER_STATE.get(user_id, {})
        if not await process_operation(user_id, 'message', event, state):
            return
        try:
            if state.get('step') == 'admin_id':
                try:
                    admin_id = int(event.text.strip())
                    USER_STATE[user_id]['admin_id'] = admin_id
                    USER_STATE[user_id]['step'] = 'admin_duration'
                    buttons = [
                        [create_colored_inline_button("1 hour", b'hour', 'primary', PREMIUM_EMOJIS['hour'])],
                        [create_colored_inline_button("1 week", b'week', 'success', PREMIUM_EMOJIS['week'])],
                        [create_colored_inline_button("20 days", b'20days', 'primary', PREMIUM_EMOJIS['days'])],
                        [create_colored_inline_button("30 days", b'30days', 'success', PREMIUM_EMOJIS['days'])],
                        [create_colored_inline_button("3 months", b'3months', 'warning', PREMIUM_EMOJIS['months'])],
                    ]
                    keyboard_rows = build_inline_keyboard(buttons)
                    await event.reply("Select admin subscription duration:", buttons=keyboard_rows)
                except ValueError:
                    await event.reply("Enter a valid numeric ID:")
                return
            if state.get('step') == 'remove_admin_id':
                try:
                    admin_id = int(event.text.strip())
                    if admin_id not in ADMINS:
                        await event.reply("This ID is not in the admin list.")
                        return
                    del ADMINS[admin_id]
                    save_data()
                    await event.reply(f"Admin with ID {admin_id} removed successfully.")
                    USER_STATE.pop(user_id)
                except ValueError:
                    await event.reply("Enter a valid numeric ID:")
                return
            if state.get('step') == 'remove_subscription_id':
                try:
                    admin_id = int(event.text.strip())
                    if admin_id not in ADMINS:
                        await event.reply("This ID does not have an active subscription.")
                        return
                    del ADMINS[admin_id]
                    save_data()
                    await event.reply(f"Subscription for user ID {admin_id} removed successfully.")
                    USER_STATE.pop(user_id)
                except ValueError:
                    await event.reply("Enter a valid numeric ID:")
                return
            if state.get('step') in ['phone', 'shared_phone']:
                phone = event.text.strip()
                if not phone.startswith('+') or len(phone) < 8:
                    await event.reply("Enter a valid phone number starting with +")
                    return
                state['phone'] = phone
                client = TelegramClient(StringSession(), API_ID, API_HASH)
                await client.connect()
                try:
                    await client.send_code_request(phone)
                    state['client'] = client
                    state['step'] = 'code' if state.get('step') == 'phone' else 'shared_code'
                    await event.reply("Verification code sent. Please enter the code:")
                except Exception as e:
                    await event.reply(f"Error sending code: {str(e)}")
                    await client.disconnect()
                    USER_STATE.pop(user_id)
                return
            if state.get('step') in ['code', 'shared_code']:
                code = event.text.strip()
                if len(code) < 4:
                    await event.reply("Invalid code. Try again:")
                    return
                client = state.get('client')
                phone = state.get('phone')
                if not client or not phone:
                    await event.reply("An error occurred. Start over.")
                    USER_STATE.pop(user_id)
                    return
                try:
                    await client.sign_in(phone, code)
                    session_str = client.session.save()
                    is_shared = state.get('step') == 'shared_code'
                    save_session_string(user_id, phone, session_str, shared=is_shared)
                    await event.reply(f"{'Shared ' if is_shared else ''}Account added successfully.")
                    await client.disconnect()
                    USER_STATE.pop(user_id)
                except errors.SessionPasswordNeededError:
                    state['step'] = 'password' if state.get('step') == 'code' else 'shared_password'
                    await event.reply("Two-step verification is enabled. Enter the password:")
                except errors.PhoneCodeInvalidError:
                    await event.reply("Invalid code. Try again:")
                except Exception as e:
                    await event.reply(f"Error signing in: {str(e)}\nStart over.")
                    await client.disconnect()
                    USER_STATE.pop(user_id)
                return
            if state.get('step') in ['password', 'shared_password']:
                password = event.text.strip()
                if not password:
                    await event.reply("Enter a valid two-step verification password:")
                    return
                client = state.get('client')
                if not client:
                    await event.reply("An error occurred. Start over.")
                    USER_STATE.pop(user_id)
                    return
                try:
                    await client.sign_in(password=password)
                    session_str = client.session.save()
                    is_shared = state.get('step') == 'shared_password'
                    save_session_string(user_id, state['phone'], session_str, shared=is_shared)
                    await event.reply(f"{'Shared ' if is_shared else ''}Account added successfully.")
                    await client.disconnect()
                    USER_STATE.pop(user_id)
                except Exception as e:
                    await event.reply(f"Invalid password: {str(e)}\nTry again.")
                return
            if state.get('step') == 'delete_phone':
                phone = event.text.strip()
                if not phone.startswith('+'):
                    await event.reply("Phone number must start with +. Try again:")
                    return
                deleted_any = False
                for file in os.listdir(SESSIONS_DIR):
                    if file.startswith(f"{user_id}_{phone}") and file.endswith(".session"):
                        os.remove(os.path.join(SESSIONS_DIR, file))
                        deleted_any = True
                for file in os.listdir(SHARED_SESSIONS_DIR):
                    if file == f"{phone}.session":
                        os.remove(os.path.join(SHARED_SESSIONS_DIR, file))
                        deleted_any = True
                delete_session_from_db(user_id, phone)
                if deleted_any:
                    await event.reply(f"Account {phone} deleted successfully.")
                else:
                    await event.reply(f"No account found for {phone}.")
                USER_STATE.pop(user_id, None)
                return
            if state.get('step') == 'startbot_target':
                target = event.text.strip()
                if not (target.startswith("@") or target.startswith("https://t.me/") or target.startswith("t.me/")):
                    await event.reply("Enter a valid username (@username) or link (https://t.me/username):")
                    return
                state['target'] = target
                sessions = state.get('sessions', [])
                state['step'] = 'startbot_count'
                await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use? Enter a number:")
                return
            if state.get('step') == 'startbot_count':
                try:
                    count = int(event.text.strip())
                    sessions = state.get('sessions', [])
                    if count < 1 or count > len(sessions):
                        await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                        return
                    state['count'] = count
                    await event.reply("Starting bot operation... Please wait.")
                    await do_startbot(event, state)
                    USER_STATE.pop(user_id, None)
                except ValueError:
                    await event.reply("Enter a valid number:")
                return
            if state.get('step') == 'report_post_link':
                post_links = [link.strip() for link in event.text.strip().split('\n') if link.strip()]
                if not post_links or len(post_links) > 6:
                    await event.reply("Enter 1 to 6 valid post links (e.g., https://t.me/channel_name/123), one per line:")
                    return
                for link in post_links:
                    if not (link.startswith("https://t.me/") or link.startswith("t.me/")):
                        await event.reply(f"Invalid link: {link}. All links must start with https://t.me/ or t.me/. Try again:")
                        return
                state['post_links'] = post_links
                buttons = []
                row = []
                for k in ['1', '2']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['3'][0], b'3', 'danger', PREMIUM_EMOJIS['warning'])])
                row = []
                for k in ['4', '5']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['6'][0], b'6', 'primary', PREMIUM_EMOJIS['info'])])
                row = []
                for k in ['7', '8']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'warning', PREMIUM_EMOJIS['warning']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['9'][0], b'9', 'danger', PREMIUM_EMOJIS['warning'])])
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'reason'
                await event.reply("Select report reason:", buttons=keyboard_rows)
                return
            if state.get('step') == 'report_profile_username':
                username = event.text.strip()
                if not (username.startswith("@") and len(username) > 1):
                    await event.reply("Invalid username. Must start with @. Try again:")
                    return
                state['username'] = username
                buttons = []
                row = []
                for k in ['1', '2']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['3'][0], b'3', 'danger', PREMIUM_EMOJIS['warning'])])
                row = []
                for k in ['4', '5']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['6'][0], b'6', 'primary', PREMIUM_EMOJIS['info'])])
                row = []
                for k in ['7', '8']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'warning', PREMIUM_EMOJIS['warning']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['9'][0], b'9', 'danger', PREMIUM_EMOJIS['warning'])])
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'reason'
                await event.reply("Select report reason:", buttons=keyboard_rows)
                return
            if state.get('step') == 'report_bot_target':
                target = event.text.strip()
                if not (target.startswith("@") or target.startswith("https://t.me/") or target.startswith("t.me/")):
                    await event.reply("Enter a valid bot username (@username) or link (https://t.me/username):")
                    return
                state['target'] = target
                buttons = []
                row = []
                for k in ['1', '2']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['3'][0], b'3', 'danger', PREMIUM_EMOJIS['warning'])])
                row = []
                for k in ['4', '5']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['6'][0], b'6', 'primary', PREMIUM_EMOJIS['info'])])
                row = []
                for k in ['7', '8']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'warning', PREMIUM_EMOJIS['warning']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['9'][0], b'9', 'danger', PREMIUM_EMOJIS['warning'])])
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'reason'
                await event.reply("Select report reason:", buttons=keyboard_rows)
                return
            if state.get('step') == 'report_account_target':
                target = event.text.strip()
                if not (target.startswith("@") and len(target) > 1):
                    await event.reply("Invalid username. Must start with @. Try again:")
                    return
                state['target'] = target
                buttons = []
                row = []
                for k in ['1', '2']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['3'][0], b'3', 'danger', PREMIUM_EMOJIS['warning'])])
                row = []
                for k in ['4', '5']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['6'][0], b'6', 'primary', PREMIUM_EMOJIS['info'])])
                row = []
                for k in ['7', '8']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'warning', PREMIUM_EMOJIS['warning']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['9'][0], b'9', 'danger', PREMIUM_EMOJIS['warning'])])
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'reason'
                await event.reply("Select report reason:", buttons=keyboard_rows)
                return
            if state.get('step') == 'manual_report_count':
                try:
                    count = int(event.text.strip())
                    sessions = state.get('sessions', [])
                    if count < 1 or count > len(sessions):
                        await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                        return
                    if not await can_use_manual_report(user_id):
                        await event.reply("You can use manual report only once per day. Try tomorrow.")
                        USER_STATE.pop(user_id, None)
                        return
                    state['count'] = count
                    state['step'] = 'manual_report_target'
                    await event.reply("Enter the target username (with @):")
                except ValueError:
                    await event.reply("Enter a valid number:")
                return
            if state.get('step') == 'manual_report_target':
                target = event.text.strip()
                if not target.startswith("@"):
                    await event.reply("Enter a valid username starting with @.")
                    return
                state['target'] = target
                buttons = []
                row = []
                for k in ['1', '2']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['3'][0], b'3', 'danger', PREMIUM_EMOJIS['warning'])])
                row = []
                for k in ['4', '5']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['report']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['6'][0], b'6', 'primary', PREMIUM_EMOJIS['info'])])
                row = []
                for k in ['7', '8']:
                    row.append(create_colored_inline_button(report_reasons[k][0], bytes(k, 'utf-8'), 'warning', PREMIUM_EMOJIS['warning']))
                buttons.append(row)
                buttons.append([create_colored_inline_button(report_reasons['9'][0], b'9', 'danger', PREMIUM_EMOJIS['warning'])])
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'manual_reason'
                await event.reply("Select report reason:", buttons=keyboard_rows)
                return
            if state.get('step') == 'manual_text':
                text = event.text
                if text.count('\n') < 3:
                    await event.reply("Message must be at least 4 lines. Try again:")
                    return
                state['custom_text'] = text
                estimated_time = estimate_completion_time(state['count'], 1, delay=120)
                await event.reply(f"Manual report started... Estimated completion time: {estimated_time} (Tehran time).")
                await do_manual_report(event, state)
                USER_STATE.pop(user_id, None)
                return
            if state.get('step') in ['select_count', 'target_link', 'reason', 'select_report_type', 'custom_reason', 'custom_reasons', 'select_language', 'count_per_account', 'enter_message', 'enter_username', 'post_link', 'select_reaction']:
                if state.get('type') == 'report':
                    await report_steps_handler(event, state)
                elif state.get('type') == 'report_post':
                    await report_post_steps_handler(event, state)
                elif state.get('type') == 'report_profile':
                    await report_profile_steps_handler(event, state)
                elif state.get('type') == 'report_bot':
                    await report_bot_steps_handler(event, state)
                elif state.get('type') == 'report_account':
                    await report_account_steps_handler(event, state)
                elif state.get('type') == 'manual_report':
                    await manual_report_steps_handler(event, state)
                elif state.get('type') == 'notoscam':
                    await notoreport_steps_handler(event, state)
                elif state.get('type') == 'blackuser':
                    await blackuser_steps_handler(event, state)
                elif state.get('type') == 'reaction':
                    await reaction_steps_handler(event, state)
                return
        finally:
            await release_operation()

    @bot.on(events.CallbackQuery)
    async def callback_handler(event):
        user_id = event.sender_id
        data = event.data.decode('utf-8')
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if is_rest_time():
            await event.reply("Accounts are currently resting. Please 
