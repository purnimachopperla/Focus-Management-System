from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime, timedelta
import bcrypt
import os
from functools import wraps

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'focusflow-deep-forest-2024')

# ─── MongoDB Atlas ────────────────────────────────────────────────────────────
MONGO_URI = os.environ.get(
    'MONGO_URI',
    'mongodb+srv://chopperlapurnima:R3aSughGLHPSB0XW@purnima.rxkv5nf.mongodb.net/?appName=Purnima'
)
client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
db = client['focusflow']
users_col     = db['users']
sessions_col  = db['focus_sessions']
rules_col     = db['block_rules']

# Create indexes for fast lookups
try:
    users_col.create_index('email', unique=True)
    sessions_col.create_index('user_id')
    rules_col.create_index([('user_id', 1), ('app_id', 1)], unique=True)
except Exception:
    pass  # Indexes may already exist

# ─── Default Apps List ────────────────────────────────────────────────────────
DEFAULT_APPS = [
    {"id": "com.instagram.android", "name": "Instagram",    "icon": "📸", "category": "social"},
    {"id": "com.zhiliaoapp.musically","name": "TikTok",     "icon": "🎵", "category": "social"},
    {"id": "com.twitter.android",    "name": "Twitter/X",   "icon": "🐦", "category": "social"},
    {"id": "com.facebook.katana",    "name": "Facebook",    "icon": "👥", "category": "social"},
    {"id": "com.snapchat.android",   "name": "Snapchat",    "icon": "👻", "category": "social"},
    {"id": "com.youtube.android",    "name": "YouTube",     "icon": "▶️", "category": "video"},
    {"id": "com.netflix.android",    "name": "Netflix",     "icon": "🎬", "category": "video"},
    {"id": "com.spotify.music",      "name": "Spotify",     "icon": "🎧", "category": "music"},
    {"id": "com.amazon.mShop",       "name": "Amazon",      "icon": "🛒", "category": "shopping"},
    {"id": "com.reddit.frontpage",   "name": "Reddit",      "icon": "🤖", "category": "social"},
    {"id": "com.discord.android",    "name": "Discord",     "icon": "💬", "category": "chat"},
    {"id": "com.whatsapp",           "name": "WhatsApp",    "icon": "💬", "category": "chat"},
    {"id": "com.pinterest",          "name": "Pinterest",   "icon": "📌", "category": "social"},
    {"id": "com.linkedin.android",   "name": "LinkedIn",    "icon": "💼", "category": "social"},
    {"id": "com.twitch.android",     "name": "Twitch",      "icon": "🎮", "category": "gaming"},
    {"id": "com.supercell.clashofclans","name":"Clash of Clans","icon":"⚔️","category":"gaming"},
]

# ─── Helpers ──────────────────────────────────────────────────────────────────
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated

def get_user():
    if 'user_id' not in session:
        return None
    return users_col.find_one({'_id': ObjectId(session['user_id'])})

def serialize(doc):
    """Convert MongoDB doc to JSON-safe dict."""
    if doc is None:
        return None
    doc['_id'] = str(doc['_id'])
    for k, v in doc.items():
        if isinstance(v, datetime):
            doc[k] = v.isoformat()
        elif isinstance(v, ObjectId):
            doc[k] = str(v)
    return doc

# ─── Auth Routes ──────────────────────────────────────────────────────────────
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/auth/register', methods=['POST'])
def register():
    data = request.get_json()
    name  = data.get('name', '').strip()
    email = data.get('email', '').strip().lower()
    pwd   = data.get('password', '')

    if not name or not email or not pwd:
        return jsonify({'error': 'All fields required'}), 400
    if users_col.find_one({'email': email}):
        return jsonify({'error': 'Email already registered'}), 409

    hashed = bcrypt.hashpw(pwd.encode(), bcrypt.gensalt())
    user_id = users_col.insert_one({
        'name': name, 'email': email, 'password': hashed,
        'created_at': datetime.utcnow(),
        'streak': 0, 'total_focus_mins': 0,
        'level': 1, 'xp': 0, 'trees': 0,
    }).inserted_id

    session['user_id'] = str(user_id)
    session['user_name'] = name
    return jsonify({'ok': True, 'redirect': '/dashboard'})

@app.route('/auth/login', methods=['POST'])
def login():
    data  = request.get_json()
    email = data.get('email', '').strip().lower()
    pwd   = data.get('password', '')
    user  = users_col.find_one({'email': email})

    if not user or not bcrypt.checkpw(pwd.encode(), user['password']):
        return jsonify({'error': 'Invalid credentials'}), 401

    session['user_id']   = str(user['_id'])
    session['user_name'] = user['name']
    return jsonify({'ok': True, 'redirect': '/dashboard'})

@app.route('/auth/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ─── Main Pages ───────────────────────────────────────────────────────────────
@app.route('/dashboard')
@login_required
def dashboard():
    user = get_user()
    # Aggregate stats
    now = datetime.utcnow()
    week_start = now - timedelta(days=7)
    uid = ObjectId(session['user_id'])

    total_sessions = sessions_col.count_documents({'user_id': uid, 'completed': True})
    week_sessions  = sessions_col.count_documents({'user_id': uid, 'completed': True,
                                                   'started_at': {'$gte': week_start}})
    # Daily focus mins for last 7 days
    pipeline = [
        {'$match': {'user_id': uid, 'completed': True, 'started_at': {'$gte': week_start}}},
        {'$group': {'_id': {'$dateToString': {'format': '%Y-%m-%d', 'date': '$started_at'}},
                    'mins': {'$sum': '$duration_mins'}}},
        {'$sort': {'_id': 1}}
    ]
    daily = list(sessions_col.aggregate(pipeline))

    recent = list(sessions_col.find({'user_id': uid, 'completed': True},
                                    sort=[('started_at', -1)], limit=5))
    recent = [serialize(s) for s in recent]

    active_rules = rules_col.count_documents({'user_id': uid, 'active': True})

    return render_template('dashboard.html',
        user=user,
        total_sessions=total_sessions,
        week_sessions=week_sessions,
        daily_data=daily,
        recent_sessions=recent,
        active_rules=active_rules,
    )

@app.route('/session')
@login_required
def focus_session():
    user = get_user()
    uid  = ObjectId(session['user_id'])
    blocked_apps = list(rules_col.find({'user_id': uid, 'active': True}))
    blocked_apps = [serialize(r) for r in blocked_apps]
    return render_template('session.html', user=user, blocked_apps=blocked_apps)

@app.route('/blocker')
@login_required
def blocker():
    user = get_user()
    uid  = ObjectId(session['user_id'])
    my_rules = list(rules_col.find({'user_id': uid}))
    blocked_ids = {r['app_id'] for r in my_rules if r.get('active')}
    return render_template('blocker.html',
        user=user,
        apps=DEFAULT_APPS,
        blocked_ids=blocked_ids,
        my_rules=[serialize(r) for r in my_rules],
    )

@app.route('/stats')
@login_required
def stats():
    user = get_user()
    return render_template('stats.html', user=user)

# ─── API: Sessions ────────────────────────────────────────────────────────────
@app.route('/api/session/start', methods=['POST'])
@login_required
def api_session_start():
    data = request.get_json()
    uid  = ObjectId(session['user_id'])
    duration = int(data.get('duration', 25))
    label    = data.get('label', 'Focus Session')

    # End any active session
    sessions_col.update_many(
        {'user_id': uid, 'completed': False},
        {'$set': {'completed': True, 'ended_at': datetime.utcnow()}}
    )
    sid = sessions_col.insert_one({
        'user_id': uid, 'label': label,
        'duration_mins': duration,
        'started_at': datetime.utcnow(),
        'completed': False, 'break_count': 0,
    }).inserted_id
    return jsonify({'ok': True, 'session_id': str(sid)})

@app.route('/api/session/complete', methods=['POST'])
@login_required
def api_session_complete():
    data = request.get_json()
    uid  = ObjectId(session['user_id'])
    sid  = data.get('session_id')
    dur  = int(data.get('actual_minutes', 0))

    sessions_col.update_one(
        {'_id': ObjectId(sid), 'user_id': uid},
        {'$set': {'completed': True, 'ended_at': datetime.utcnow(),
                  'duration_mins': dur}}
    )
    # Award XP and update stats
    xp_gained = max(dur * 2, 10)
    trees_gained = 1 if dur >= 20 else 0
    users_col.update_one({'_id': uid}, {
        '$inc': {'total_focus_mins': dur, 'xp': xp_gained, 'trees': trees_gained}
    })
    # Level up (every 500 XP)
    user = get_user()
    new_level = max(1, user.get('xp', 0) // 500 + 1)
    if new_level > user.get('level', 1):
        users_col.update_one({'_id': uid}, {'$set': {'level': new_level}})
    return jsonify({'ok': True, 'xp': xp_gained, 'trees': trees_gained})

# ─── API: Block Rules ─────────────────────────────────────────────────────────
@app.route('/api/rules', methods=['GET'])
@login_required
def api_get_rules():
    uid = ObjectId(session['user_id'])
    rules = list(rules_col.find({'user_id': uid}))
    return jsonify([serialize(r) for r in rules])

@app.route('/api/rules/toggle', methods=['POST'])
@login_required
def api_toggle_rule():
    data   = request.get_json()
    uid    = ObjectId(session['user_id'])
    app_id = data.get('app_id')
    active = data.get('active', True)
    app_name = data.get('app_name', app_id)
    icon     = data.get('icon', '📱')

    existing = rules_col.find_one({'user_id': uid, 'app_id': app_id})
    if existing:
        rules_col.update_one({'_id': existing['_id']}, {'$set': {'active': active}})
    else:
        rules_col.insert_one({
            'user_id': uid, 'app_id': app_id, 'app_name': app_name,
            'icon': icon, 'active': active, 'created_at': datetime.utcnow(),
            'schedule': None,
        })
    return jsonify({'ok': True, 'active': active})

@app.route('/api/rules/schedule', methods=['POST'])
@login_required
def api_set_schedule():
    data   = request.get_json()
    uid    = ObjectId(session['user_id'])
    app_id = data.get('app_id')
    schedule = data.get('schedule')  # {start: "HH:MM", end: "HH:MM", days: [...]}
    rules_col.update_one(
        {'user_id': uid, 'app_id': app_id},
        {'$set': {'schedule': schedule}}
    )
    return jsonify({'ok': True})

# ─── API: Stats ───────────────────────────────────────────────────────────────
@app.route('/api/stats/weekly')
@login_required
def api_weekly_stats():
    uid       = ObjectId(session['user_id'])
    now       = datetime.utcnow()
    week_ago  = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    # Last 7 days daily
    daily_pipeline = [
        {'$match': {'user_id': uid, 'completed': True, 'started_at': {'$gte': week_ago}}},
        {'$group': {'_id': {'$dateToString': {'format': '%a', 'date': '$started_at'}},
                    'mins': {'$sum': '$duration_mins'},
                    'count': {'$sum': 1}}},
    ]
    daily = {d['_id']: d for d in sessions_col.aggregate(daily_pipeline)}

    # Last 30 days for calendar
    month_pipeline = [
        {'$match': {'user_id': uid, 'completed': True, 'started_at': {'$gte': month_ago}}},
        {'$group': {'_id': {'$dateToString': {'format': '%Y-%m-%d', 'date': '$started_at'}},
                    'mins': {'$sum': '$duration_mins'}}},
    ]
    monthly = {d['_id']: d['mins'] for d in sessions_col.aggregate(month_pipeline)}

    user = get_user()
    return jsonify({
        'daily': daily,
        'monthly': monthly,
        'total_focus_mins': user.get('total_focus_mins', 0),
        'trees': user.get('trees', 0),
        'xp': user.get('xp', 0),
        'level': user.get('level', 1),
        'streak': user.get('streak', 0),
    })

# ─── Companion App API (for mobile) ───────────────────────────────────────────
@app.route('/api/companion/rules/<token>')
def companion_rules(token):
    """Mobile companion app calls this to get current block rules."""
    user = users_col.find_one({'companion_token': token})
    if not user:
        return jsonify({'error': 'Invalid token'}), 401
    uid   = user['_id']
    rules = list(rules_col.find({'user_id': uid, 'active': True},
                                {'_id': 0, 'app_id': 1, 'schedule': 1}))
    return jsonify({'blocked_apps': rules, 'user': user.get('name', '')})

@app.route('/api/companion/generate-token', methods=['POST'])
@login_required
def generate_companion_token():
    import secrets
    uid   = ObjectId(session['user_id'])
    token = secrets.token_urlsafe(24)
    users_col.update_one({'_id': uid}, {'$set': {'companion_token': token}})
    return jsonify({'token': token})

@app.context_processor
def inject_now():
    return {'now_hour': datetime.utcnow().hour}

if __name__ == '__main__':
    app.run(debug=True, port=5000)