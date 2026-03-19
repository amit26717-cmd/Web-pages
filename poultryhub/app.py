from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from datetime import datetime
from functools import wraps
import os, random, sqlite3

app = Flask(__name__)
app.secret_key = 'poultryhub_secret_2024'
DB_PATH = os.path.join(app.root_path, 'instance', 'poultryhub.db')
UPLOAD_FOLDER = os.path.join(app.root_path, 'static', 'images', 'uploads')
ALLOWED = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ─── DB HELPERS ───────────────────────────────────────────────────────────────

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db:
        db.close()

def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rv = cur.fetchall()
    return (rv[0] if rv else None) if one else rv

def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid

def allowed_file(fn):
    return '.' in fn and fn.rsplit('.', 1)[1].lower() in ALLOWED

# ─── SCHEMA & SEED ────────────────────────────────────────────────────────────

SCHEMA = """
CREATE TABLE IF NOT EXISTS user (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT UNIQUE NOT NULL,
    email TEXT,
    password_hash TEXT,
    user_type TEXT,
    is_verified INTEGER DEFAULT 0,
    is_approved INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now')),
    farm_name TEXT DEFAULT '',
    farm_address TEXT DEFAULT '',
    state TEXT DEFAULT '',
    district TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    latitude REAL,
    longitude REAL,
    delivery_radius REAL DEFAULT 20,
    delivery_charge REAL DEFAULT 50,
    delivery_available INTEGER DEFAULT 1,
    bio TEXT DEFAULT '',
    profile_image TEXT,
    avg_rating REAL DEFAULT 0,
    total_ratings INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS listing (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER NOT NULL REFERENCES user(id),
    title TEXT NOT NULL,
    description TEXT DEFAULT '',
    chicken_type TEXT DEFAULT 'broiler',
    price_per_kg REAL NOT NULL,
    stock_kg REAL NOT NULL,
    min_order_kg REAL DEFAULT 1,
    image TEXT,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    buyer_id INTEGER REFERENCES user(id),
    farmer_id INTEGER REFERENCES user(id),
    listing_id INTEGER REFERENCES listing(id),
    delivery_partner_id INTEGER REFERENCES user(id),
    quantity_kg REAL,
    total_price REAL,
    delivery_charge REAL DEFAULT 0,
    delivery_type TEXT DEFAULT 'pickup',
    status TEXT DEFAULT 'pending',
    delivery_address TEXT DEFAULT '',
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS rating (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    farmer_id INTEGER REFERENCES user(id),
    buyer_id INTEGER REFERENCES user(id),
    order_id INTEGER REFERENCES orders(id),
    stars INTEGER,
    review TEXT DEFAULT '',
    is_fake INTEGER DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS otp (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT,
    otp_code TEXT,
    created_at TEXT DEFAULT (datetime('now'))
);
"""

def init_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    db.commit()
    row = db.execute("SELECT COUNT(*) c FROM user").fetchone()
    if row['c'] > 0:
        db.close()
        return
    # Admin
    db.execute("INSERT INTO user (name,phone,email,password_hash,user_type,is_verified,is_approved) VALUES (?,?,?,?,?,1,1)",
               ('Admin','9000000000','admin@poultryhub.in',generate_password_hash('admin123'),'admin'))
    # Sample farmers
    sample = [
        ('Ravi Kumar','9111111111','Ravi Poultry Farm','Maharashtra','Pune','broiler',180,4.5,12,50,25,'Quality broiler farm since 2010. Hygienic processing guaranteed.'),
        ('Sunita Devi','9222222222','Sunita Broiler Farm','Andhra Pradesh','Guntur','desi',280,4.8,25,60,30,'Premium desi chicken, free-range farming. No antibiotics.'),
        ('Mohan Singh','9333333333','Singh Chicken House','Punjab','Ludhiana','broiler',160,4.2,8,40,20,'Fresh broilers daily. Bulk orders welcome. Best prices.'),
        ('Lakshmi Farms','9444444444','Lakshmi Poultry','Tamil Nadu','Coimbatore','desi',350,4.7,31,80,35,'Organic desi chicken. Pure farm fresh. Home delivery available.'),
        ('Abdul Rashid','9555555555','Rashid Desi Chicken','Uttar Pradesh','Lucknow','layer',220,3.9,5,55,20,'Authentic country chicken from our village farm in Lucknow.'),
        ('Gita Patel','9666666666','Patel Egg & Chicken','Gujarat','Ahmedabad','layer',190,4.6,19,70,30,'Layer and broiler varieties. Daily fresh stock, call for bulk rates.'),
    ]
    for i,(name,phone,farm,state,dist,ctype,price,rating,nrating,charge,radius,bio) in enumerate(sample):
        ph = generate_password_hash('farmer123')
        cur = db.execute("""INSERT INTO user (name,phone,email,password_hash,user_type,is_verified,is_approved,
            farm_name,state,district,delivery_available,delivery_charge,delivery_radius,avg_rating,total_ratings,bio)
            VALUES (?,?,?,?,?,1,1,?,?,?,1,?,?,?,?,?)""",
            (name,phone,f'farmer{i+1}@test.com',ph,'farmer',farm,state,dist,charge,radius,rating,nrating,bio))
        fid = cur.lastrowid
        db.execute("""INSERT INTO listing (farmer_id,title,description,chicken_type,price_per_kg,stock_kg,min_order_kg)
            VALUES (?,?,?,?,?,?,1)""",
            (fid,f'Fresh {ctype.title()} Chicken',f'Farm-fresh {ctype} chicken. Hygienically processed and delivered.',ctype,price,200+i*50))
    # Buyer
    db.execute("INSERT INTO user (name,phone,email,password_hash,user_type,is_verified,is_approved) VALUES (?,?,?,?,?,1,1)",
               ('Test Buyer','9777777777','buyer@test.com',generate_password_hash('buyer123'),'buyer'))
    # Delivery
    db.execute("INSERT INTO user (name,phone,email,password_hash,user_type,is_verified,is_approved) VALUES (?,?,?,?,?,1,1)",
               ('Delivery Express','9888888888','delivery@test.com',generate_password_hash('delivery123'),'delivery'))
    db.commit()
    db.close()
    print("✅ PoultryHub DB initialised with sample data.")

# ─── AUTH ─────────────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def deco(*a, **kw):
        if 'user_id' not in session:
            flash('Please login first.', 'warning')
            return redirect(url_for('login'))
        return f(*a, **kw)
    return deco

def gen_otp(phone):
    code = str(random.randint(100000, 999999))
    execute("DELETE FROM otp WHERE phone=?", (phone,))
    execute("INSERT INTO otp (phone,otp_code) VALUES (?,?)", (phone, code))
    return code

def recalc_rating(farmer_id):
    rows = query("SELECT stars FROM rating WHERE farmer_id=? AND is_fake=0", (farmer_id,))
    if rows:
        avg = round(sum(r['stars'] for r in rows) / len(rows), 1)
        execute("UPDATE user SET avg_rating=?,total_ratings=? WHERE id=?", (avg, len(rows), farmer_id))
    else:
        execute("UPDATE user SET avg_rating=0,total_ratings=0 WHERE id=?", (farmer_id,))

# ─── ROUTES ───────────────────────────────────────────────────────────────────

@app.route('/')
def home():
    farmers  = query("SELECT * FROM user WHERE user_type='farmer' AND is_approved=1 AND is_active=1 ORDER BY avg_rating DESC LIMIT 6")
    listings = query("""SELECT l.*,u.name farmer_name,u.farm_name,u.avg_rating FROM listing l
                        JOIN user u ON l.farmer_id=u.id WHERE l.is_active=1 ORDER BY l.created_at DESC LIMIT 8""")
    # attach listings to each farmer card
    farmer_cards = []
    for f in farmers:
        fl = query("SELECT * FROM listing WHERE farmer_id=? AND is_active=1 LIMIT 3", (f['id'],))
        farmer_cards.append({'f': f, 'listings': fl})
    stats = {
        'farmers': query("SELECT COUNT(*) c FROM user WHERE user_type='farmer' AND is_approved=1", one=True)['c'],
        'buyers':  query("SELECT COUNT(*) c FROM user WHERE user_type='buyer'", one=True)['c'],
        'orders':  query("SELECT COUNT(*) c FROM orders", one=True)['c'],
        'states':  query("SELECT COUNT(DISTINCT state) c FROM user WHERE user_type='farmer' AND state!=''", one=True)['c'],
    }
    return render_template('home.html', farmer_cards=farmer_cards, listings=listings, stats=stats)

@app.route('/register/<user_type>', methods=['GET','POST'])
def register(user_type):
    if request.method == 'POST':
        phone = request.form.get('phone','').strip()
        if query("SELECT id FROM user WHERE phone=?", (phone,), one=True):
            flash('This phone number is already registered.', 'danger')
            return redirect(url_for('register', user_type=user_type))
        otp = gen_otp(phone)
        session['reg_data'] = {
            'name': request.form.get('name',''), 'phone': phone,
            'password': request.form.get('password',''), 'email': request.form.get('email',''),
            'user_type': user_type,
            'farm_name': request.form.get('farm_name',''),
            'farm_address': request.form.get('farm_address',''),
            'state': request.form.get('state',''),
            'district': request.form.get('district',''),
            'pincode': request.form.get('pincode',''),
        }
        flash(f'OTP sent to {phone}. Demo OTP: {otp}', 'info')
        return redirect(url_for('verify_otp'))
    return render_template('register.html', user_type=user_type)

@app.route('/verify-otp', methods=['GET','POST'])
def verify_otp():
    if request.method == 'POST':
        entered = request.form.get('otp','').strip()
        data = session.get('reg_data')
        if not data:
            return redirect(url_for('home'))
        rec = query("SELECT * FROM otp WHERE phone=? AND otp_code=?", (data['phone'], entered), one=True)
        if not rec:
            flash('Invalid OTP. Please try again.', 'danger')
            return redirect(url_for('verify_otp'))
        approved = 1 if data['user_type'] == 'buyer' else 0
        execute("""INSERT INTO user (name,phone,email,password_hash,user_type,is_verified,is_approved,
                   farm_name,farm_address,state,district,pincode) VALUES (?,?,?,?,?,1,?,?,?,?,?,?)""",
                (data['name'], data['phone'], data['email'],
                 generate_password_hash(data['password']), data['user_type'], approved,
                 data.get('farm_name',''), data.get('farm_address',''),
                 data.get('state',''), data.get('district',''), data.get('pincode','')))
        execute("DELETE FROM otp WHERE phone=?", (data['phone'],))
        session.pop('reg_data', None)
        flash('✅ Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('verify_otp.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        phone = request.form.get('phone','').strip()
        pwd   = request.form.get('password','')
        user  = query("SELECT * FROM user WHERE phone=?", (phone,), one=True)
        if user and check_password_hash(user['password_hash'], pwd):
            session.update({'user_id': user['id'], 'user_type': user['user_type'], 'user_name': user['name']})
            flash(f'Welcome back, {user["name"]}! 🐓', 'success')
            t = user['user_type']
            return redirect(url_for('admin_panel' if t=='admin' else 'farmer_dashboard' if t=='farmer' else 'delivery_dashboard' if t=='delivery' else 'home'))
        flash('Invalid phone number or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('home'))

# ─── FARMER ───────────────────────────────────────────────────────────────────

@app.route('/farmer/dashboard')
@login_required
def farmer_dashboard():
    farmer = query("SELECT * FROM user WHERE id=?", (session['user_id'],), one=True)
    listings = query("SELECT * FROM listing WHERE farmer_id=? ORDER BY created_at DESC", (farmer['id'],))
    orders = query("""SELECT o.*,l.title listing_title,u.name buyer_name
                      FROM orders o LEFT JOIN listing l ON o.listing_id=l.id
                      LEFT JOIN user u ON o.buyer_id=u.id
                      WHERE o.farmer_id=? ORDER BY o.created_at DESC LIMIT 15""", (farmer['id'],))
    ratings = query("""SELECT r.*,u.name buyer_name FROM rating r LEFT JOIN user u ON r.buyer_id=u.id
                       WHERE r.farmer_id=? AND r.is_fake=0 ORDER BY r.created_at DESC LIMIT 5""", (farmer['id'],))
    dps = query("SELECT * FROM user WHERE user_type='delivery' AND is_approved=1 AND is_active=1")
    return render_template('farmer_dashboard.html', farmer=farmer, listings=listings,
                           orders=orders, ratings=ratings, delivery_partners=dps)

@app.route('/farmer/listing/add', methods=['POST'])
@login_required
def add_listing():
    fid = session['user_id']
    img = None
    f = request.files.get('image')
    if f and f.filename and allowed_file(f.filename):
        fn = secure_filename(f"{fid}_{int(datetime.utcnow().timestamp())}_{f.filename}")
        f.save(os.path.join(UPLOAD_FOLDER, fn))
        img = fn
    execute("""INSERT INTO listing (farmer_id,title,description,chicken_type,price_per_kg,stock_kg,min_order_kg,image)
               VALUES (?,?,?,?,?,?,?,?)""",
            (fid, request.form['title'], request.form.get('description',''),
             request.form.get('chicken_type','broiler'),
             float(request.form.get('price_per_kg',0)), float(request.form.get('stock_kg',0)),
             float(request.form.get('min_order_kg',1)), img))
    flash('Listing added successfully! 🐔', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/farmer/listing/update/<int:lid>', methods=['POST'])
@login_required
def update_listing(lid):
    lst = query("SELECT * FROM listing WHERE id=?", (lid,), one=True)
    if not lst or lst['farmer_id'] != session['user_id']:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('farmer_dashboard'))
    img = lst['image']
    f = request.files.get('image')
    if f and f.filename and allowed_file(f.filename):
        fn = secure_filename(f"{session['user_id']}_{int(datetime.utcnow().timestamp())}_{f.filename}")
        f.save(os.path.join(UPLOAD_FOLDER, fn))
        img = fn
    active = 1 if request.form.get('is_active') == 'on' else 0
    execute("UPDATE listing SET price_per_kg=?,stock_kg=?,is_active=?,image=? WHERE id=?",
            (float(request.form.get('price_per_kg', lst['price_per_kg'])),
             float(request.form.get('stock_kg', lst['stock_kg'])), active, img, lid))
    flash('Listing updated!', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/farmer/settings/update', methods=['POST'])
@login_required
def update_farmer_settings():
    fid = session['user_id']
    farmer = query("SELECT * FROM user WHERE id=?", (fid,), one=True)
    img = farmer['profile_image']
    f = request.files.get('profile_image')
    if f and f.filename and allowed_file(f.filename):
        fn = secure_filename(f"profile_{fid}_{f.filename}")
        f.save(os.path.join(UPLOAD_FOLDER, fn))
        img = fn
    da = 1 if request.form.get('delivery_available') == 'on' else 0
    execute("""UPDATE user SET farm_name=?,farm_address=?,delivery_radius=?,delivery_charge=?,
               delivery_available=?,bio=?,state=?,district=?,profile_image=? WHERE id=?""",
            (request.form.get('farm_name', farmer['farm_name']),
             request.form.get('farm_address', farmer['farm_address']),
             float(request.form.get('delivery_radius', farmer['delivery_radius'])),
             float(request.form.get('delivery_charge', farmer['delivery_charge'])),
             da, request.form.get('bio', farmer['bio']),
             request.form.get('state', farmer['state']),
             request.form.get('district', farmer['district']), img, fid))
    flash('Settings saved!', 'success')
    return redirect(url_for('farmer_dashboard'))

@app.route('/farmer/order/assign', methods=['POST'])
@login_required
def assign_delivery():
    oid = request.form.get('order_id')
    pid = request.form.get('partner_id')
    o   = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if not o or o['farmer_id'] != session['user_id']:
        flash('Unauthorized.', 'danger')
    else:
        execute("UPDATE orders SET delivery_partner_id=?,status='assigned' WHERE id=?", (pid, oid))
        flash('Delivery partner assigned!', 'success')
    return redirect(url_for('farmer_dashboard'))

# ─── DIRECTORY & PROFILE ──────────────────────────────────────────────────────

@app.route('/farmers')
def farmers_directory():
    q = request.args.get('q','')
    state = request.args.get('state','')
    district = request.args.get('district','')
    sql  = "SELECT * FROM user WHERE user_type='farmer' AND is_approved=1 AND is_active=1"
    args = []
    if q:
        sql += " AND (farm_name LIKE ? OR name LIKE ?)"; args += [f'%{q}%',f'%{q}%']
    if state:
        sql += " AND state=?"; args.append(state)
    if district:
        sql += " AND district LIKE ?"; args.append(f'%{district}%')
    sql += " ORDER BY avg_rating DESC"
    raw = query(sql, args)
    enriched = []
    for f in raw:
        ls = query("SELECT * FROM listing WHERE farmer_id=? AND is_active=1 LIMIT 3", (f['id'],))
        enriched.append({'farmer': f, 'listings': ls})
    states = query("SELECT DISTINCT state FROM user WHERE user_type='farmer' AND state!='' ORDER BY state")
    return render_template('farmers_directory.html', enriched=enriched, states=states,
                           q=q, state=state, district=district, total=len(enriched))

@app.route('/farmer/profile/<int:fid>')
def farmer_profile(fid):
    farmer = query("SELECT * FROM user WHERE id=? AND user_type='farmer'", (fid,), one=True)
    if not farmer:
        flash('Farmer not found.', 'danger')
        return redirect(url_for('farmers_directory'))
    listings = query("SELECT * FROM listing WHERE farmer_id=? AND is_active=1", (fid,))
    ratings  = query("""SELECT r.*,u.name buyer_name FROM rating r
                        LEFT JOIN user u ON r.buyer_id=u.id
                        WHERE r.farmer_id=? AND r.is_fake=0 ORDER BY r.created_at DESC""", (fid,))
    return render_template('farmer_profile.html', farmer=farmer, listings=listings, ratings=ratings)

# ─── ORDERS ───────────────────────────────────────────────────────────────────

@app.route('/order/<int:listing_id>', methods=['GET','POST'])
@login_required
def place_order(listing_id):
    lst = query("SELECT l.*,u.name farmer_name,u.farm_name,u.phone farmer_phone,"
                "u.delivery_available,u.delivery_charge,u.avg_rating,u.id farmer_id,u.state,u.district "
                "FROM listing l JOIN user u ON l.farmer_id=u.id WHERE l.id=?", (listing_id,), one=True)
    if not lst:
        flash('Listing not found.', 'danger')
        return redirect(url_for('home'))
    farmer = query("SELECT * FROM user WHERE id=?", (lst['farmer_id'],), one=True)
    if request.method == 'POST':
        qty    = float(request.form.get('quantity_kg', 1))
        dtype  = request.form.get('delivery_type','pickup')
        charge = lst['delivery_charge'] if dtype=='delivery' else 0
        total  = qty * lst['price_per_kg'] + charge
        execute("""INSERT INTO orders (buyer_id,farmer_id,listing_id,quantity_kg,total_price,
                   delivery_charge,delivery_type,delivery_address,status) VALUES (?,?,?,?,?,?,?,?,?)""",
                (session['user_id'],lst['farmer_id'],listing_id,qty,total,
                 charge,dtype,request.form.get('delivery_address',''),'pending'))
        execute("UPDATE listing SET stock_kg=MAX(0,stock_kg-?) WHERE id=?", (qty, listing_id))
        flash('🎉 Order placed! The farmer will contact you shortly.', 'success')
        return redirect(url_for('farmer_profile', fid=lst['farmer_id']))
    return render_template('order.html', listing=lst, farmer=farmer)

@app.route('/rate/<int:farmer_id>', methods=['POST'])
@login_required
def rate_farmer(farmer_id):
    stars  = int(request.form.get('stars', 3))
    review = request.form.get('review','')
    ex = query("SELECT id FROM rating WHERE farmer_id=? AND buyer_id=?", (farmer_id, session['user_id']), one=True)
    if ex:
        execute("UPDATE rating SET stars=?,review=? WHERE id=?", (stars, review, ex['id']))
    else:
        execute("INSERT INTO rating (farmer_id,buyer_id,stars,review) VALUES (?,?,?,?)",
                (farmer_id, session['user_id'], stars, review))
    recalc_rating(farmer_id)
    flash('Thanks for your review!', 'success')
    return redirect(url_for('farmer_profile', fid=farmer_id))

# ─── DELIVERY ─────────────────────────────────────────────────────────────────

@app.route('/delivery/dashboard')
@login_required
def delivery_dashboard():
    partner = query("SELECT * FROM user WHERE id=?", (session['user_id'],), one=True)
    orders  = query("""SELECT o.*,l.title listing_title,
                       uf.name farmer_name,uf.phone farmer_phone,uf.farm_name,
                       ub.name buyer_name,ub.phone buyer_phone
                       FROM orders o
                       LEFT JOIN listing l ON o.listing_id=l.id
                       LEFT JOIN user uf ON o.farmer_id=uf.id
                       LEFT JOIN user ub ON o.buyer_id=ub.id
                       WHERE o.delivery_partner_id=? ORDER BY o.created_at DESC""", (partner['id'],))
    total     = len(orders)
    delivered = sum(1 for o in orders if o['status']=='delivered')
    pending   = sum(1 for o in orders if o['status'] in ('assigned','pending'))
    return render_template('delivery_dashboard.html', partner=partner, orders=orders,
                           total=total, delivered=delivered, pending=pending)

@app.route('/delivery/order/<int:oid>/<action>', methods=['POST'])
@login_required
def delivery_action(oid, action):
    o = query("SELECT * FROM orders WHERE id=?", (oid,), one=True)
    if not o or o['delivery_partner_id'] != session['user_id']:
        flash('Unauthorized.', 'danger')
        return redirect(url_for('delivery_dashboard'))
    if action == 'accept':    execute("UPDATE orders SET status='in_transit' WHERE id=?", (oid,))
    elif action == 'reject':  execute("UPDATE orders SET status='pending',delivery_partner_id=NULL WHERE id=?", (oid,))
    elif action == 'delivered': execute("UPDATE orders SET status='delivered' WHERE id=?", (oid,))
    flash(f'Order updated: {action}.', 'success')
    return redirect(url_for('delivery_dashboard'))

# ─── ADMIN ────────────────────────────────────────────────────────────────────

@app.route('/admin')
@login_required
def admin_panel():
    if session.get('user_type') != 'admin':
        flash('Admin access only.', 'danger')
        return redirect(url_for('home'))
    pf  = query("SELECT * FROM user WHERE user_type='farmer'  AND is_approved=0 AND is_active=1")
    pd  = query("SELECT * FROM user WHERE user_type='delivery' AND is_approved=0 AND is_active=1")
    af  = query("SELECT * FROM user WHERE user_type='farmer' ORDER BY created_at DESC")
    al  = query("SELECT l.*,u.name farmer_name,u.farm_name FROM listing l JOIN user u ON l.farmer_id=u.id ORDER BY l.created_at DESC LIMIT 30")
    ao  = query("SELECT o.*,l.title listing_title FROM orders o LEFT JOIN listing l ON o.listing_id=l.id ORDER BY o.created_at DESC LIMIT 30")
    rev = query("SELECT r.*,uf.farm_name,uf.name farmer_name FROM rating r LEFT JOIN user uf ON r.farmer_id=uf.id ORDER BY r.created_at DESC")
    return render_template('admin.html', pending_farmers=pf, pending_delivery=pd,
                           all_farmers=af, all_listings=al, all_orders=ao, all_reviews=rev)

@app.route('/admin/approve/<int:uid>', methods=['POST'])
@login_required
def admin_approve(uid):
    if session.get('user_type') != 'admin': return redirect(url_for('home'))
    execute("UPDATE user SET is_approved=1 WHERE id=?", (uid,))
    u = query("SELECT name FROM user WHERE id=?", (uid,), one=True)
    flash(f'✅ {u["name"]} approved!', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/reject/<int:uid>', methods=['POST'])
@login_required
def admin_reject(uid):
    if session.get('user_type') != 'admin': return redirect(url_for('home'))
    execute("UPDATE user SET is_active=0 WHERE id=?", (uid,))
    flash('Account deactivated.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/listing/<int:lid>/remove', methods=['POST'])
@login_required
def admin_remove_listing(lid):
    if session.get('user_type') != 'admin': return redirect(url_for('home'))
    execute("UPDATE listing SET is_active=0 WHERE id=?", (lid,))
    flash('Listing removed.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/review/<int:rid>/fake', methods=['POST'])
@login_required
def admin_mark_fake(rid):
    if session.get('user_type') != 'admin': return redirect(url_for('home'))
    r = query("SELECT farmer_id FROM rating WHERE id=?", (rid,), one=True)
    execute("UPDATE rating SET is_fake=1 WHERE id=?", (rid,))
    if r: recalc_rating(r['farmer_id'])
    flash('Review marked as fake.', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/api/farmers/search')
def api_search():
    q = request.args.get('q',''); state = request.args.get('state','')
    sql = "SELECT id,name,farm_name,state,district,avg_rating,total_ratings,delivery_available,delivery_charge FROM user WHERE user_type='farmer' AND is_approved=1 AND is_active=1"
    args = []
    if q:     sql += " AND (farm_name LIKE ? OR name LIKE ?)"; args += [f'%{q}%',f'%{q}%']
    if state: sql += " AND state=?"; args.append(state)
    sql += " ORDER BY avg_rating DESC"
    return jsonify([dict(f) for f in query(sql, args)])

# ─── BOOT ─────────────────────────────────────────────────────────────────────

with app.app_context():
    init_db()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
