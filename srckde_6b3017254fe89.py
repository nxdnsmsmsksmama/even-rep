import os
import asyncio
import random
from datetime import datetime, timedelta, date
import pytz
import logging
import json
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

DATA_DIR = os.environ.get("DATA_DIR", "/data")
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

# Also log to stdout so Railway logs are visible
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


def create_colored_inline_button(text, callback_data, style='primary', emoji_id=None):
    if isinstance(callback_data, str):
        callback_data = callback_data.encode("utf-8")
    return {
        "text": text,
        "callback_data": callback_data,
        "style": style,
        "icon_custom_emoji_id": int(emoji_id) if emoji_id else None,
    }


def create_colored_url_button(text, url, style='primary', emoji_id=None):
    return {
        "text": text,
        "url": url,
        "style": style,
        "icon_custom_emoji_id": int(emoji_id) if emoji_id else None,
    }


def _telegram_style(style, emoji_id=None):
    if style == "warning":
        style = "primary"
    kwargs = {
        "bg_primary": style == "primary",
        "bg_danger": style == "danger",
        "bg_success": style == "success",
    }
    if emoji_id:
        kwargs["icon"] = int(emoji_id)
    try:
        return KeyboardButtonStyle(**kwargs)
    except (NameError, TypeError, AttributeError):
        return None


def _make_inline_button(btn):
    text = btn["text"]
    data = btn.get("callback_data")
    style = btn.get("style")
    emoji_id = btn.get("icon_custom_emoji_id")
    try:
        return Button.inline(
            text,
            data,
            style=style if style in ("primary", "success", "danger") else (
                "primary" if style == "warning" else None
            ),
            icon=emoji_id,
        )
    except (TypeError, AttributeError):
        pass
    raw_style = _telegram_style(style, emoji_id)
    if raw_style is not None:
        try:
            return KeyboardButtonCallback(
                text=text,
                data=data if isinstance(data, bytes) else str(data).encode("utf-8"),
                style=raw_style,
            )
        except (TypeError, AttributeError):
            pass
    return Button.inline(text, data)


def _make_url_button(btn):
    text = btn["text"]
    url = btn["url"]
    style = btn.get("style")
    emoji_id = btn.get("icon_custom_emoji_id")
    try:
        return Button.url(
            text,
            url,
            style=style if style in ("primary", "success", "danger") else (
                "primary" if style == "warning" else None
            ),
            icon=emoji_id,
        )
    except (TypeError, AttributeError):
        pass
    raw_style = _telegram_style(style, emoji_id)
    if raw_style is not None:
        try:
            return KeyboardButtonUrl(text=text, url=url, style=raw_style)
        except (TypeError, AttributeError):
            pass
    return Button.url(text, url)


def build_inline_keyboard(buttons_data):
    rows = []
    for row in buttons_data:
        rows.append([
            _make_url_button(btn) if "url" in btn else _make_inline_button(btn)
            for btn in row
        ])
    return rows


def save_data():
    with open(DATA_FILE, 'w') as f:
        json.dump({
            'admins': {str(k): {'expires': v['expires'].isoformat(), 'activated': v['activated'].isoformat()} for k, v in ADMINS.items()},
            'referrals': {str(k): v for k, v in REFERRALS.items()},
            'report_history': {str(k): [t.isoformat() for t in v] for k, v in REPORT_HISTORY.items()},
            'manual_report_dates': {str(k): v.isoformat() for k, v in MANUAL_REPORT_DATES.items()}
        }, f)


def load_data():
    global ADMINS, REFERRALS, REPORT_HISTORY, MANUAL_REPORT_DATES
    try:
        with open(DATA_FILE, 'r') as f:
            data = json.load(f)
            ADMINS = {int(k): {'expires': datetime.fromisoformat(v['expires']), 'activated': datetime.fromisoformat(v['activated'])} for k, v in data.get('admins', {}).items()}
            REFERRALS = {int(k): v for k, v in data.get('referrals', {}).items()}
            REPORT_HISTORY = {int(k): [datetime.fromisoformat(t) for t in v] for k, v in data.get('report_history', {}).items()}
            MANUAL_REPORT_DATES = {int(k): datetime.fromisoformat(v).date() for k, v in data.get('manual_report_dates', {}).items()}
    except FileNotFoundError:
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
    load_data()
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

    @bot.on(events.CallbackQuery(data=b'subscription_time'))
    async def subscription_time_cb(event):
        user_id = event.sender_id
        current_time = datetime.now(pytz.timezone('Asia/Tehran'))
        if user_id != OWNER_ID and (user_id not in ADMINS or ADMINS[user_id]['expires'] < current_time):
            await event.answer("Contact @rexxae to subscribe.", alert=True)
            return
        if user_id == OWNER_ID:
            await event.reply("You are the bot owner and do not need a subscription!")
            return
        expires = ADMINS[user_id]['expires']
        activated = ADMINS[user_id].get('activated', expires - timedelta(days=30))
        days_left = (expires - current_time).days
        hours_left = int((expires - current_time).total_seconds() / 3600)
        await event.reply(
            f"Subscription status:\n"
            f"Activated: {activated.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Expires: {expires.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Time remaining: {days_left} days ({hours_left} hours)"
        )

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
            await event.reply("Accounts are currently resting. Please try again later.")
            return
        if user_id != OWNER_ID and (user_id not in ADMINS or ADMINS[user_id]['expires'] < current_time):
            await event.answer("Contact @OWNERZONlX to subscribe.", alert=True)
            return
        state = USER_STATE.get(user_id, {})
        if not await process_operation(user_id, 'callback', event, state):
            return
        try:
            if data in ['addaccount', 'addsharedaccount', 'deleteaccount', 'listaccount', 'listsharedaccount', 'report', 'report_post', 'report_profile', 'report_bot', 'report_account', 'manual_report', 'notoreport', 'blackuser', 'reaction', 'startbot', 'subscription_time']:
                sessions = get_user_sessions(user_id)
                if data in ['report', 'report_post', 'report_profile', 'report_bot', 'report_account', 'manual_report', 'notoreport', 'blackuser', 'reaction', 'startbot'] and not sessions:
                    await event.reply("No active accounts found.")
                    return
                if data == 'addaccount':
                    USER_STATE[user_id] = {'step': 'phone'}
                    await event.reply("Enter phone number (with +):")
                elif data == 'addsharedaccount':
                    if user_id != OWNER_ID:
                        await event.answer("Only the owner can add shared accounts!", alert=True)
                        return
                    USER_STATE[user_id] = {'step': 'shared_phone'}
                    await event.reply("Enter shared account phone number (with +):")
                elif data == 'deleteaccount':
                    USER_STATE[user_id] = {'step': 'delete_phone'}
                    await event.reply("Enter the phone number to delete (with +):")
                elif data == 'listaccount':
                    if not sessions:
                        await event.reply("No active accounts found.")
                        return
                    accounts_info = []
                    for session_file in sessions:
                        is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
                        phone = session_file.split("_")[1].replace(".session", "") if not is_shared else session_file.replace(".session", "")
                        status = await check_account_status(session_file, is_shared)
                        accounts_info.append(f"- {phone} — Status: {status} {'(shared)' if is_shared else ''}")
                    msg = f"You have {len(sessions)} connected accounts:\n" + "\n".join(accounts_info)
                    await event.reply(msg)
                elif data == 'listsharedaccount':
                    await list_shared_account(event)
                elif data == 'report':
                    penalty_msg = await check_report_penalty(user_id, current_time)
                    if penalty_msg:
                        await event.reply(penalty_msg)
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'report'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reporting? Enter a number:")
                elif data == 'report_post':
                    penalty_msg = await check_report_penalty(user_id, current_time)
                    if penalty_msg:
                        await event.reply(penalty_msg)
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'report_post'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reporting the post? Enter a number:")
                elif data == 'report_profile':
                    penalty_msg = await check_report_penalty(user_id, current_time)
                    if penalty_msg:
                        await event.reply(penalty_msg)
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'report_profile'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reporting the profile? Enter a number:")
                elif data == 'report_bot':
                    penalty_msg = await check_report_penalty(user_id, current_time)
                    if penalty_msg:
                        await event.reply(penalty_msg)
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'report_bot'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reporting the bot? Enter a number:")
                elif data == 'report_account':
                    penalty_msg = await check_report_penalty(user_id, current_time)
                    if penalty_msg:
                        await event.reply(penalty_msg)
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'report_account'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reporting the account? Enter a number:")
                elif data == 'manual_report':
                    if not await can_use_manual_report(user_id):
                        await event.answer("You can use manual report only once per day!", alert=True)
                        return
                    USER_STATE[user_id] = {'step': 'manual_report_count', 'sessions': sessions, 'type': 'manual_report'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for manual report? Enter a number:")
                elif data == 'notoreport':
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'notoscam'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for sending to @notoscam? Enter a number:")
                elif data == 'blackuser':
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'blackuser'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for blocking? Enter a number:")
                elif data == 'reaction':
                    USER_STATE[user_id] = {'step': 'select_count', 'sessions': sessions, 'type': 'reaction'}
                    await event.reply(f"You have {len(sessions)} active accounts.\nHow many accounts to use for reactions? Enter a number:")
                elif data == 'startbot':
                    USER_STATE[user_id] = {'step': 'startbot_target', 'sessions': sessions, 'type': 'startbot'}
                    await event.reply("Enter the bot username (@username) or link (https://t.me/username):")
                elif data == 'subscription_time':
                    await subscription_time_cb(event)
                return
            if state.get('step') == 'admin_duration':
                admin_id = state.get('admin_id')
                if not admin_id:
                    await event.reply("An error occurred. Start over.")
                    USER_STATE.pop(user_id)
                    return
                current_time = datetime.now(pytz.timezone('Asia/Tehran'))
                if data == 'hour':
                    expires = current_time + timedelta(hours=1)
                elif data == 'week':
                    expires = current_time + timedelta(days=7)
                elif data == '20days':
                    expires = current_time + timedelta(days=20)
                elif data == '30days':
                    expires = current_time + timedelta(days=30)
                elif data == '3months':
                    expires = current_time + timedelta(days=90)
                else:
                    await event.answer("Invalid option!", alert=True)
                    return
                ADMINS[admin_id] = {'expires': expires, 'activated': current_time}
                save_data()
                await event.reply(f"Admin with ID {admin_id} added with expiration: {expires.strftime('%Y-%m-%d %H:%M:%S')}.")
                USER_STATE.pop(user_id)
                return
            if state.get('step') == 'reason' and data in report_reasons:
                state['reason_key'] = data
                state['step'] = 'count_per_account'
                await event.edit("Enter the number of reports per account (1-50):")
                return
            if state.get('step') == 'select_report_type' and data in report_types:
                state['report_type'] = data
                if data == 'manual':
                    state['step'] = 'custom_reasons'
                    await event.edit("Enter at least 4 custom report messages, one per line (or /skip for default if not scam):")
                else:
                    state['step'] = 'custom_reason'
                    await event.edit("Enter custom report message (or /skip to use default):")
                return
            if state.get('step') == 'manual_reason' and data in report_reasons:
                state['reason_key'] = data
                state['step'] = 'manual_text'
                await event.edit("Enter your custom report message (minimum 4 lines):")
                return
            if state.get('step') == 'select_reaction' and (data in reaction_options or data == 'random'):
                state['reaction'] = data
                await event.reply(f"Sending {'random ' if data == 'random' else ''}reaction {reaction_options.get(data, ('', 'Random'))[1]}...")
                await do_reaction(event, state)
                USER_STATE.pop(user_id, None)
                return
            await event.answer("Invalid option!", alert=True)
        finally:
            await release_operation()

    async def report_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'target_link'
                await event.reply("Enter the channel/group username (@username) or link (https://t.me/username):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'target_link':
            target = event.text.strip()
            if not (target.startswith("https://t.me/") or target.startswith("t.me/") or target.startswith("@")):
                await event.reply("Enter a valid username (@username) or link (https://t.me/username):")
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
        elif step == 'count_per_account':
            try:
                count_per_account = int(event.text.strip())
                if count_per_account < 1 or count_per_account > 50:
                    await event.reply("Number of reports per account must be between 1 and 50. Try again:")
                    return
                state['count_per_account'] = count_per_account
                buttons = [
                    [
                        create_colored_inline_button(report_types['api']['name'], b'api', 'primary', PREMIUM_EMOJIS['rocket']),
                        create_colored_inline_button(report_types['request']['name'], b'request', 'warning', PREMIUM_EMOJIS['lock'])
                    ],
                    [create_colored_inline_button(report_types['manual']['name'], b'manual', 'success', PREMIUM_EMOJIS['manual'])],
                ]
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'select_report_type'
                await event.reply("ریپورتی که می‌خوای بزنی چطوری باشه؟\n"
                                  f"API: {report_types['api']['desc']}\n"
                                  f"Request: {report_types['request']['desc']}\n"
                                  f"Manual: {report_types['manual']['desc']}", buttons=keyboard_rows)
            except ValueError:
                await event.reply("Enter a valid number between 1 and 50:")
        elif step == 'custom_reason':
            custom = event.text.strip()
            if custom == '/skip':
                if state['reason_key'] == '9':
                    custom = random.choice(scam_messages)
                else:
                    custom = report_reasons[state['reason_key']][2]
            state['custom_reason'] = custom
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report(event, state)
            USER_STATE.pop(user_id, None)
        elif step == 'custom_reasons':
            customs = [msg.strip() for msg in event.text.strip().split('\n') if msg.strip()]
            if len(customs) < 4:
                await event.reply("You must enter at least 4 messages, one per line (or /skip for default if not scam). Try again:")
                return
            if event.text.strip() == '/skip':
                if state['reason_key'] == '9':
                    customs = scam_messages
                else:
                    customs = [report_reasons[state['reason_key']][2]] * 4
            state['custom_reasons'] = customs
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report(event, state)
            USER_STATE.pop(user_id, None)

    async def report_post_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'report_post_link'
                await event.reply("Enter 1 to 6 post links (e.g., https://t.me/channel_name/123), one per line:")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'count_per_account':
            try:
                count_per_account = int(event.text.strip())
                if count_per_account < 1 or count_per_account > 50:
                    await event.reply("Number of reports per account must be between 1 and 50. Try again:")
                    return
                state['count_per_account'] = count_per_account
                buttons = [
                    [
                        create_colored_inline_button(report_types['api']['name'], b'api', 'primary', PREMIUM_EMOJIS['rocket']),
                        create_colored_inline_button(report_types['request']['name'], b'request', 'warning', PREMIUM_EMOJIS['lock'])
                    ],
                    [create_colored_inline_button(report_types['manual']['name'], b'manual', 'success', PREMIUM_EMOJIS['manual'])],
                ]
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'select_report_type'
                await event.reply("ریپورتی که می‌خوای بزنی چطوری باشه؟\n"
                                  f"API: {report_types['api']['desc']}\n"
                                  f"Request: {report_types['request']['desc']}\n"
                                  f"Manual: {report_types['manual']['desc']}", buttons=keyboard_rows)
            except ValueError:
                await event.reply("Enter a valid number between 1 and 50:")
        elif step == 'custom_reason':
            custom = event.text.strip()
            if custom == '/skip':
                if state['reason_key'] == '9':
                    custom = random.choice(scam_messages)
                else:
                    custom = report_reasons[state['reason_key']][2]
            state['custom_reason'] = custom
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'] * len(state['post_links']))
            await event.reply(f"Reporting posts started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_post(event, state)
            USER_STATE.pop(user_id, None)
        elif step == 'custom_reasons':
            customs = [msg.strip() for msg in event.text.strip().split('\n') if msg.strip()]
            if len(customs) < 4:
                await event.reply("You must enter at least 4 messages, one per line (or /skip for default if not scam). Try again:")
                return
            if event.text.strip() == '/skip':
                if state['reason_key'] == '9':
                    customs = scam_messages
                else:
                    customs = [report_reasons[state['reason_key']][2]] * 4
            state['custom_reasons'] = customs
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'] * len(state['post_links']))
            await event.reply(f"Reporting posts started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_post(event, state)
            USER_STATE.pop(user_id, None)

    async def report_profile_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'report_profile_username'
                await event.reply("Enter the target username (with @):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'count_per_account':
            try:
                count_per_account = int(event.text.strip())
                if count_per_account < 1 or count_per_account > 50:
                    await event.reply("Number of reports per account must be between 1 and 50. Try again:")
                    return
                state['count_per_account'] = count_per_account
                buttons = [
                    [
                        create_colored_inline_button(report_types['api']['name'], b'api', 'primary', PREMIUM_EMOJIS['rocket']),
                        create_colored_inline_button(report_types['request']['name'], b'request', 'warning', PREMIUM_EMOJIS['lock'])
                    ],
                    [create_colored_inline_button(report_types['manual']['name'], b'manual', 'success', PREMIUM_EMOJIS['manual'])],
                ]
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'select_report_type'
                await event.reply("ریپورتی که می‌خوای بزنی چطوری باشه؟\n"
                                  f"API: {report_types['api']['desc']}\n"
                                  f"Request: {report_types['request']['desc']}\n"
                                  f"Manual: {report_types['manual']['desc']}", buttons=keyboard_rows)
            except ValueError:
                await event.reply("Enter a valid number between 1 and 50:")
        elif step == 'custom_reason':
            custom = event.text.strip()
            if custom == '/skip':
                if state['reason_key'] == '9':
                    custom = random.choice(scam_messages)
                else:
                    custom = report_reasons[state['reason_key']][2]
            state['custom_reason'] = custom
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting profile started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_profile(event, state)
            USER_STATE.pop(user_id, None)
        elif step == 'custom_reasons':
            customs = [msg.strip() for msg in event.text.strip().split('\n') if msg.strip()]
            if len(customs) < 4:
                await event.reply("You must enter at least 4 messages, one per line (or /skip for default if not scam). Try again:")
                return
            if event.text.strip() == '/skip':
                if state['reason_key'] == '9':
                    customs = scam_messages
                else:
                    customs = [report_reasons[state['reason_key']][2]] * 4
            state['custom_reasons'] = customs
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting profile started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_profile(event, state)
            USER_STATE.pop(user_id, None)

    async def report_bot_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'report_bot_target'
                await event.reply("Enter the bot username (@username) or link (https://t.me/username):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'count_per_account':
            try:
                count_per_account = int(event.text.strip())
                if count_per_account < 1 or count_per_account > 50:
                    await event.reply("Number of reports per account must be between 1 and 50. Try again:")
                    return
                state['count_per_account'] = count_per_account
                buttons = [
                    [
                        create_colored_inline_button(report_types['api']['name'], b'api', 'primary', PREMIUM_EMOJIS['rocket']),
                        create_colored_inline_button(report_types['request']['name'], b'request', 'warning', PREMIUM_EMOJIS['lock'])
                    ],
                    [create_colored_inline_button(report_types['manual']['name'], b'manual', 'success', PREMIUM_EMOJIS['manual'])],
                ]
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'select_report_type'
                await event.reply("ریپورتی که می‌خوای بزنی چطوری باشه؟\n"
                                  f"API: {report_types['api']['desc']}\n"
                                  f"Request: {report_types['request']['desc']}\n"
                                  f"Manual: {report_types['manual']['desc']}", buttons=keyboard_rows)
            except ValueError:
                await event.reply("Enter a valid number between 1 and 50:")
        elif step == 'custom_reason':
            custom = event.text.strip()
            if custom == '/skip':
                if state['reason_key'] == '9':
                    custom = random.choice(scam_messages)
                else:
                    custom = report_reasons[state['reason_key']][2]
            state['custom_reason'] = custom
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting bot started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_bot(event, state)
            USER_STATE.pop(user_id, None)
        elif step == 'custom_reasons':
            customs = [msg.strip() for msg in event.text.strip().split('\n') if msg.strip()]
            if len(customs) < 4:
                await event.reply("You must enter at least 4 messages, one per line (or /skip for default if not scam). Try again:")
                return
            if event.text.strip() == '/skip':
                if state['reason_key'] == '9':
                    customs = scam_messages
                else:
                    customs = [report_reasons[state['reason_key']][2]] * 4
            state['custom_reasons'] = customs
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting bot started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_bot(event, state)
            USER_STATE.pop(user_id, None)

    async def report_account_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'report_account_target'
                await event.reply("Enter the target username (with @):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'count_per_account':
            try:
                count_per_account = int(event.text.strip())
                if count_per_account < 1 or count_per_account > 50:
                    await event.reply("Number of reports per account must be between 1 and 50. Try again:")
                    return
                state['count_per_account'] = count_per_account
                buttons = [
                    [
                        create_colored_inline_button(report_types['api']['name'], b'api', 'primary', PREMIUM_EMOJIS['rocket']),
                        create_colored_inline_button(report_types['request']['name'], b'request', 'warning', PREMIUM_EMOJIS['lock'])
                    ],
                    [create_colored_inline_button(report_types['manual']['name'], b'manual', 'success', PREMIUM_EMOJIS['manual'])],
                ]
                keyboard_rows = build_inline_keyboard(buttons)
                state['step'] = 'select_report_type'
                await event.reply("ریپورتی که می‌خوای بزنی چطوری باشه؟\n"
                                  f"API: {report_types['api']['desc']}\n"
                                  f"Request: {report_types['request']['desc']}\n"
                                  f"Manual: {report_types['manual']['desc']}", buttons=keyboard_rows)
            except ValueError:
                await event.reply("Enter a valid number between 1 and 50:")
        elif step == 'custom_reason':
            custom = event.text.strip()
            if custom == '/skip':
                if state['reason_key'] == '9':
                    custom = random.choice(scam_messages)
                else:
                    custom = report_reasons[state['reason_key']][2]
            state['custom_reason'] = custom
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting account started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_account(event, state)
            USER_STATE.pop(user_id, None)
        elif step == 'custom_reasons':
            customs = [msg.strip() for msg in event.text.strip().split('\n') if msg.strip()]
            if len(customs) < 4:
                await event.reply("You must enter at least 4 messages, one per line (or /skip for default if not scam). Try again:")
                return
            if event.text.strip() == '/skip':
                if state['reason_key'] == '9':
                    customs = scam_messages
                else:
                    customs = [report_reasons[state['reason_key']][2]] * 4
            state['custom_reasons'] = customs
            estimated_time = estimate_completion_time(state['count'], state['count_per_account'])
            await event.reply(f"Reporting account started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_report_account(event, state)
            USER_STATE.pop(user_id, None)

    async def manual_report_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'manual_report_count':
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
        elif step == 'manual_report_target':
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
        elif step == 'manual_text':
            text = event.text
            if text.count('\n') < 3:
                await event.reply("Message must be at least 4 lines. Try again:")
                return
            state['custom_text'] = text
            estimated_time = estimate_completion_time(state['count'], 1, delay=120)
            await event.reply(f"Manual report started... Estimated completion time: {estimated_time} (Tehran time).")
            await do_manual_report(event, state)
            USER_STATE.pop(user_id, None)

    async def do_report(event, state):
        user_id = event.sender_id
        target = state['target']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        count_per_account = state['count_per_account']
        sessions = state['sessions'][:state['count']]
        report_type = state.get('report_type', 'api')
        custom_msgs = state.get('custom_reasons', [state.get('custom_reason', report_reasons[reason_key][2])])
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    if target.startswith("@"):
                        entity = await client.get_entity(target)
                    else:
                        entity = await client.get_entity(target.replace("https://t.me/", "").replace("t.me/", ""))
                    target_id = entity.id
                    if not await join_channel(client, entity, session_file):
                        fail += 1
                        error_messages.append(f"{session_file}: Could not join channel/group")
                        continue
                    for _ in range(count_per_account):
                        custom_msg = random.choice(custom_msgs)
                        if reason_key == '9' and report_type != 'manual':
                            custom_msg = random.choice(scam_messages)
                        try:
                            await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_msg))
                            success += 1
                            if report_type == 'api':
                                await asyncio.sleep(6)
                            elif report_type == 'request':
                                await asyncio.sleep(random.randint(9, 10))
                                await client.get_entity(entity)
                            elif report_type == 'manual':
                                await asyncio.sleep(random.randint(3, 9))
                        except errors.FloodWaitError as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                            logging.error(f"Flood wait error reporting {target} for {session_file}: {e.seconds} seconds")
                            break
                        except Exception as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Error reporting - {str(e)}")
                            logging.error(f"Error reporting {target} for {session_file}: {str(e)}")
                            break
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error getting entity - {str(e)}")
                    logging.error(f"Error getting entity {target} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Report channel/group operation completed\n"
            f"Target: {target} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Report channel/group", target, target_id, msg)

    async def do_report_post(event, state):
        user_id = event.sender_id
        post_links = state['post_links']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        count_per_account = state['count_per_account']
        sessions = state['sessions'][:state['count']]
        report_type = state.get('report_type', 'api')
        custom_msgs = state.get('custom_reasons', [state.get('custom_reason', report_reasons[reason_key][2])])
        success = 0
        fail = 0
        error_messages = []
        channel_ids = set()
        for post_link in post_links:
            try:
                parts = post_link.replace("https://t.me/", "").replace("t.me/", "").split("/")
                if len(parts) < 2:
                    raise ValueError("Invalid post link")
                channel = parts[0]
                try:
                    msg_id = int(parts[1])
                except ValueError:
                    raise ValueError("Post ID must be a number")
                for session_file in sessions:
                    is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
                    path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
                    client = None
                    try:
                        with open(path, 'r') as f:
                            session_str = f.read()
                        client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                        await client.start()
                        try:
                            entity = await client.get_entity("@" + channel if not channel.startswith("@") else channel)
                            channel_ids.add(entity.id)
                            if not await join_channel(client, entity, session_file):
                                error_messages.append(f"{session_file}: Could not join channel for post {post_link}")
                                fail += 1
                                continue
                            message = await client.get_messages(entity, ids=msg_id)
                            if message is None:
                                error_messages.append(f"{session_file}: Post not found or inaccessible for {post_link}")
                                logging.error(f"Post not found or inaccessible {post_link} for {session_file}")
                                fail += 1
                                continue
                            for _ in range(count_per_account):
                                custom_msg = random.choice(custom_msgs)
                                if reason_key == '9' and report_type != 'manual':
                                    custom_msg = random.choice(scam_messages)
                                try:
                                    await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_msg))
                                    success += 1
                                    if report_type == 'api':
                                        await asyncio.sleep(6)
                                    elif report_type == 'request':
                                        await asyncio.sleep(random.randint(9, 10))
                                        await client.get_entity(entity)
                                    elif report_type == 'manual':
                                        await asyncio.sleep(random.randint(3, 9))
                                except errors.FloodWaitError as e:
                                    error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds) for post {post_link}")
                                    logging.error(f"Flood wait error reporting post {post_link} for {session_file}: {e.seconds} seconds")
                                    fail += 1
                                    break
                                except Exception as e:
                                    error_messages.append(f"{session_file}: Error sending report for post {post_link} - {str(e)}")
                                    logging.error(f"Error reporting post {post_link} for {session_file}: {str(e)}")
                                    fail += 1
                                    break
                        except Exception as e:
                            error_messages.append(f"{session_file}: Error getting channel for post {post_link} - {str(e)}")
                            logging.error(f"Error getting channel for post {post_link} for {session_file}: {str(e)}")
                            fail += 1
                        finally:
                            if client:
                                await client.disconnect()
                    except Exception as e:
                        error_messages.append(f"{session_file}: Error reading session for post {post_link} - {str(e)}")
                        logging.error(f"Error reading session {session_file} for post {post_link}: {str(e)}")
                        fail += 1
                    finally:
                        if client:
                            await client.disconnect()
            except Exception as e:
                error_messages.append(f"Invalid post link {post_link}: {str(e)}")
                logging.error(f"Invalid post link {post_link}: {str(e)}")
                fail += 1
        channel_id_str = ", ".join(str(cid) for cid in channel_ids) if channel_ids else "Unknown"
        user_msg = (
            f"Post report operation completed\n"
            f"Posts processed: {len(post_links)}\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account per post: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        group_msg = (
            f"Post report operation completed\n"
            f"Posts processed: {len(post_links)}\n"
            f"Channel IDs: {channel_id_str}\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account per post: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            user_msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
            group_msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(user_msg)
        await send_to_report_group(bot, "Report post", post_links, channel_id_str, group_msg)

    async def do_report_profile(event, state):
        user_id = event.sender_id
        username = state['username']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        count_per_account = state['count_per_account']
        sessions = state['sessions'][:state['count']]
        report_type = state.get('report_type', 'api')
        custom_msgs = state.get('custom_reasons', [state.get('custom_reason', report_reasons[reason_key][2])])
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    entity = await client.get_entity(username)
                    target_id = entity.id
                    for _ in range(count_per_account):
                        custom_msg = random.choice(custom_msgs)
                        if reason_key == '9' and report_type != 'manual':
                            custom_msg = random.choice(scam_messages)
                        try:
                            await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_msg))
                            success += 1
                            if report_type == 'api':
                                await asyncio.sleep(6)
                            elif report_type == 'request':
                                await asyncio.sleep(random.randint(9, 10))
                                await client.get_entity(entity)
                            elif report_type == 'manual':
                                await asyncio.sleep(random.randint(3, 9))
                        except errors.FloodWaitError as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                            logging.error(f"Flood wait error reporting profile {username} for {session_file}: {e.seconds} seconds")
                            break
                        except Exception as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Error reporting profile - {str(e)}")
                            logging.error(f"Error reporting profile {username} for {session_file}: {str(e)}")
                            break
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error getting entity - {str(e)}")
                    logging.error(f"Error getting entity {username} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Profile report operation completed\n"
            f"Target: {username} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Report profile", username, target_id, msg)

    async def do_report_bot(event, state):
        user_id = event.sender_id
        target = state['target']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        count_per_account = state['count_per_account']
        sessions = state['sessions'][:state['count']]
        report_type = state.get('report_type', 'api')
        custom_msgs = state.get('custom_reasons', [state.get('custom_reason', report_reasons[reason_key][2])])
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    if target.startswith("@"):
                        entity = await client.get_entity(target)
                    else:
                        entity = await client.get_entity(target.replace("https://t.me/", "").replace("t.me/", ""))
                    target_id = entity.id
                    for _ in range(count_per_account):
                        custom_msg = random.choice(custom_msgs)
                        if reason_key == '9' and report_type != 'manual':
                            custom_msg = random.choice(scam_messages)
                        try:
                            await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_msg))
                            success += 1
                            if report_type == 'api':
                                await asyncio.sleep(6)
                            elif report_type == 'request':
                                await asyncio.sleep(random.randint(9, 10))
                                await client.get_entity(entity)
                            elif report_type == 'manual':
                                await asyncio.sleep(random.randint(3, 9))
                        except errors.FloodWaitError as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                            logging.error(f"Flood wait error reporting bot {target} for {session_file}: {e.seconds} seconds")
                            break
                        except Exception as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Error reporting bot - {str(e)}")
                            logging.error(f"Error reporting bot {target} for {session_file}: {str(e)}")
                            break
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error getting entity - {str(e)}")
                    logging.error(f"Error getting entity {target} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Bot report operation completed\n"
            f"Target: {target} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Report bot", target, target_id, msg)

    async def do_report_account(event, state):
        user_id = event.sender_id
        target = state['target']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        count_per_account = state['count_per_account']
        sessions = state['sessions'][:state['count']]
        report_type = state.get('report_type', 'api')
        custom_msgs = state.get('custom_reasons', [state.get('custom_reason', report_reasons[reason_key][2])])
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    entity = await client.get_entity(target)
                    target_id = entity.id
                    for _ in range(count_per_account):
                        custom_msg = random.choice(custom_msgs)
                        if reason_key == '9' and report_type != 'manual':
                            custom_msg = random.choice(scam_messages)
                        try:
                            await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_msg))
                            success += 1
                            if report_type == 'api':
                                await asyncio.sleep(6)
                            elif report_type == 'request':
                                await asyncio.sleep(random.randint(9, 10))
                                await client.get_entity(entity)
                            elif report_type == 'manual':
                                await asyncio.sleep(random.randint(3, 9))
                        except errors.FloodWaitError as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                            logging.error(f"Flood wait error reporting account {target} for {session_file}: {e.seconds} seconds")
                            break
                        except Exception as e:
                            fail += 1
                            error_messages.append(f"{session_file}: Error reporting account - {str(e)}")
                            logging.error(f"Error reporting account {target} for {session_file}: {str(e)}")
                            break
                except errors.PeerIdInvalidError:
                    fail += 1
                    error_messages.append(f"{session_file}: Invalid user ID for {target}")
                    logging.error(f"Invalid user ID {target} for {session_file}")
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error getting entity - {str(e)}")
                    logging.error(f"Error getting entity {target} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Account report operation completed\n"
            f"Target: {target} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Type: {report_types[report_type]['name']}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Reports per account: {count_per_account}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Report account", target, target_id, msg)

    async def do_manual_report(event, state):
        user_id = event.sender_id
        target = state['target']
        reason_key = state['reason_key']
        reason = report_reasons[reason_key][1]
        sessions = state['sessions'][:state['count']]
        custom_text = state['custom_text']
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    entity = await client.get_entity(target)
                    target_id = entity.id
                    try:
                        await client(ReportPeerRequest(peer=entity, reason=reason, message=custom_text))
                        success += 1
                        await asyncio.sleep(120)
                    except errors.FloodWaitError as e:
                        fail += 1
                        error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                        logging.error(f"Flood wait error manual reporting {target} for {session_file}: {e.seconds} seconds")
                    except Exception as e:
                        fail += 1
                        error_messages.append(f"{session_file}: Error manual reporting - {str(e)}")
                        logging.error(f"Error manual reporting {target} for {session_file}: {str(e)}")
                except errors.PeerIdInvalidError:
                    fail += 1
                    error_messages.append(f"{session_file}: Invalid user ID for {target}")
                    logging.error(f"Invalid user ID {target} for {session_file}")
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error getting entity - {str(e)}")
                    logging.error(f"Error getting entity {target} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        MANUAL_REPORT_DATES[user_id] = date.today()
        save_data()
        msg = (
            f"Manual report operation completed\n"
            f"Target: {target} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Reason: {report_reasons[reason_key][0]}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Manual report", target, target_id, msg)

    async def notoreport_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'enter_message'
                await event.reply("Enter the message to send to @notoscam:")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'enter_message':
            message = event.text.strip()
            if not message:
                await event.reply("Message cannot be empty. Try again:")
                return
            state['message'] = message
            await event.reply("Sending messages to @notoscam... Please wait.")
            await do_notoreport(event, state)
            USER_STATE.pop(user_id, None)

    async def do_notoreport(event, state):
        user_id = event.sender_id
        message = state['message']
        sessions = state['sessions'][:state['count']]
        success = 0
        fail = 0
        error_messages = []
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    await client.send_message('notoscam', message)
                    success += 1
                    await asyncio.sleep(4)
                except errors.FloodWaitError as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                    logging.error(f"Flood wait error sending to @notoscam for {session_file}: {e.seconds} seconds")
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error sending message - {str(e)}")
                    logging.error(f"Error sending to @notoscam for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Send to @notoscam operation completed\n"
            f"Accounts used: {len(sessions)}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Send to @notoscam", None, None, msg)

    async def blackuser_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'enter_username'
                await event.reply("Enter the username to block (with @):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'enter_username':
            username = event.text.strip()
            if not (username.startswith("@") and len(username) > 1):
                await event.reply("Invalid username. Must start with @. Try again:")
                return
            state['username'] = username
            await event.reply("Blocking user... Please wait.")
            await do_blackuser(event, state)
            USER_STATE.pop(user_id, None)

    async def do_blackuser(event, state):
        user_id = event.sender_id
        username = state['username']
        sessions = state['sessions'][:state['count']]
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    entity = await client.get_entity(username)
                    target_id = entity.id
                    await client(BlockRequest(id=entity))
                    success += 1
                    await asyncio.sleep(4)
                except errors.FloodWaitError as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                    logging.error(f"Flood wait error blocking {username} for {session_file}: {e.seconds} seconds")
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error blocking user - {str(e)}")
                    logging.error(f"Error blocking {username} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Block user operation completed\n"
            f"Target: {username} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Accounts used: {len(sessions)}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Block user", username, target_id, msg)

    async def reaction_steps_handler(event, state):
        user_id = event.sender_id
        step = state.get('step')
        if step == 'select_count':
            try:
                count = int(event.text.strip())
                sessions = state.get('sessions', [])
                if count < 1 or count > len(sessions):
                    await event.reply(f"Number must be between 1 and {len(sessions)}. Try again:")
                    return
                state['count'] = count
                state['step'] = 'post_link'
                await event.reply("Enter the post link (e.g., https://t.me/channel_name/123):")
            except ValueError:
                await event.reply("Enter a valid number:")
        elif step == 'post_link':
            post_link = event.text.strip()
            if not (post_link.startswith("https://t.me/") or post_link.startswith("t.me/")):
                await event.reply("Enter a valid post link (e.g., https://t.me/channel_name/123):")
                return
            state['post_link'] = post_link
            buttons = []
            row = []
            for k in ['1', '2']:
                row.append(create_colored_inline_button(reaction_options[k][1], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['reaction']))
            buttons.append(row)
            buttons.append([create_colored_inline_button(reaction_options['3'][1], b'3', 'danger', PREMIUM_EMOJIS['dislike'])])
            row = []
            for k in ['4', '5']:
                row.append(create_colored_inline_button(reaction_options[k][1], bytes(k, 'utf-8'), 'danger', PREMIUM_EMOJIS['reaction']))
            buttons.append(row)
            buttons.append([create_colored_inline_button(reaction_options['6'][1], b'6', 'warning', PREMIUM_EMOJIS['heart'])])
            row = []
            for k in ['7', '8']:
                row.append(create_colored_inline_button(reaction_options[k][1], bytes(k, 'utf-8'), 'primary', PREMIUM_EMOJIS['heart']))
            buttons.append(row)
            buttons.append([create_colored_inline_button(reaction_options['random'][1], b'random', 'success', PREMIUM_EMOJIS['star'])])
            keyboard_rows = build_inline_keyboard(buttons)
            state['step'] = 'select_reaction'
            await event.reply("Select reaction:", buttons=keyboard_rows)

    async def do_reaction(event, state):
        user_id = event.sender_id
        post_link = state['post_link']
        reaction = state['reaction']
        sessions = state['sessions'][:state['count']]
        success = 0
        fail = 0
        error_messages = []
        channel_id = None
        try:
            parts = post_link.replace("https://t.me/", "").replace("t.me/", "").split("/")
            if len(parts) < 2:
                raise ValueError("Invalid post link")
            channel = parts[0]
            try:
                msg_id = int(parts[1])
            except ValueError:
                raise ValueError("Post ID must be a number")
            for session_file in sessions:
                is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
                path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
                client = None
                try:
                    with open(path, 'r') as f:
                        session_str = f.read()
                    client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                    await client.start()
                    try:
                        entity = await client.get_entity("@" + channel if not channel.startswith("@") else channel)
                        channel_id = entity.id
                        if not await join_channel(client, entity, session_file):
                            error_messages.append(f"{session_file}: Could not join channel for post {post_link}")
                            fail += 1
                            continue
                        message = await client.get_messages(entity, ids=msg_id)
                        if message is None:
                            error_messages.append(f"{session_file}: Post not found or inaccessible for {post_link}")
                            logging.error(f"Post not found or inaccessible {post_link} for {session_file}")
                            fail += 1
                            continue
                        selected_reaction = reaction_options[reaction][0] if reaction != 'random' else random.choice([v[0] for v in reaction_options.values() if v[0] is not None])
                        await client(SendReactionRequest(peer=entity, msg_id=msg_id, reaction=[selected_reaction]))
                        success += 1
                        await asyncio.sleep(4)
                    except errors.FloodWaitError as e:
                        error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds) for post {post_link}")
                        logging.error(f"Flood wait error sending reaction for {post_link} for {session_file}: {e.seconds} seconds")
                        fail += 1
                    except Exception as e:
                        error_messages.append(f"{session_file}: Error sending reaction for {post_link} - {str(e)}")
                        logging.error(f"Error sending reaction for {post_link} for {session_file}: {str(e)}")
                        fail += 1
                    finally:
                        if client:
                            await client.disconnect()
                except Exception as e:
                    error_messages.append(f"{session_file}: Error reading session for post {post_link} - {str(e)}")
                    logging.error(f"Error reading session {session_file} for post {post_link}: {str(e)}")
                    fail += 1
                finally:
                    if client:
                        await client.disconnect()
        except Exception as e:
            error_messages.append(f"Invalid post link {post_link}: {str(e)}")
            logging.error(f"Invalid post link {post_link}: {str(e)}")
            fail += 1
        msg = (
            f"Reaction operation completed\n"
            f"Post: {post_link} (Channel ID: {channel_id if channel_id else 'Unknown'})\n"
            f"Reaction: {reaction_options.get(reaction, ('', 'Random'))[1]}\n"
            f"Accounts used: {len(sessions)}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Reaction", post_link, channel_id, msg)

    async def do_startbot(event, state):
        user_id = event.sender_id
        target = state['target']
        count = state['count']
        sessions = state['sessions'][:count]
        success = 0
        fail = 0
        error_messages = []
        target_id = None
        for session_file in sessions:
            is_shared = session_file in os.listdir(SHARED_SESSIONS_DIR)
            path = os.path.join(SHARED_SESSIONS_DIR if is_shared else SESSIONS_DIR, session_file)
            client = None
            try:
                with open(path, 'r') as f:
                    session_str = f.read()
                client = TelegramClient(StringSession(session_str), API_ID, API_HASH)
                await client.start()
                try:
                    if target.startswith("@"):
                        entity = await client.get_entity(target)
                    else:
                        entity = await client.get_entity(target.replace("https://t.me/", "").replace("t.me/", ""))
                    target_id = entity.id
                    await client.send_message(entity, "/start")
                    success += 1
                    await asyncio.sleep(4)
                except errors.FloodWaitError as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Flood wait ({e.seconds} seconds)")
                    logging.error(f"Flood wait error starting bot {target} for {session_file}: {e.seconds} seconds")
                except Exception as e:
                    fail += 1
                    error_messages.append(f"{session_file}: Error starting bot - {str(e)}")
                    logging.error(f"Error starting bot {target} for {session_file}: {str(e)}")
                finally:
                    if client:
                        await client.disconnect()
            except Exception as e:
                fail += 1
                error_messages.append(f"{session_file}: Error reading session - {str(e)}")
                logging.error(f"Error reading session {session_file}: {str(e)}")
            finally:
                if client:
                    await client.disconnect()
        msg = (
            f"Start bot operation completed\n"
            f"Target: {target} (ID: {target_id if target_id else 'Unknown'})\n"
            f"Accounts used: {len(sessions)}\n"
            f"Successful: {success}\n"
            f"Failed: {fail}"
        )
        if error_messages:
            msg += "\n\nErrors:\n" + "\n".join(f"- {err}" for err in error_messages)
        await event.reply(msg)
        await send_to_report_group(bot, "Start bot", target, target_id, msg)

    await bot.run_until_disconnected()


if __name__ == '__main__':
    asyncio.run(main())