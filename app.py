import os
import io
import base64
import requests
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from flask import Flask, request, render_template, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv

# ── Load environment variables from .env file ──────────────────────────────────
load_dotenv()

app = Flask(__name__)

# ── Security: all sensitive values from environment, NOT hardcoded ─────────────
app.secret_key = os.environ.get("SECRET_KEY", "fallback-dev-key-change-in-production")
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

# ── Upload folder setup ────────────────────────────────────────────────────────
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 5 * 1024 * 1024  # 5MB max file size

# ── Database setup ─────────────────────────────────────────────────────────────
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ── User model ─────────────────────────────────────────────────────────────────
class User(UserMixin, db.Model):
    id       = db.Column(db.Integer, primary_key=True)
    email    = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)

# ── Login manager ──────────────────────────────────────────────────────────────
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ── Helper: generate spending chart ───────────────────────────────────────────
def save_plot(df):
    if df is not None and 'Category' in df.columns and 'Amount' in df.columns:
        expenses = df[df['Amount'] < 0]
        if expenses.empty:
            return None
        category_spending = expenses.groupby('Category')['Amount'].sum().abs()
        fig, ax = plt.subplots(figsize=(4, 4))
        category_spending.plot.pie(ax=ax, autopct='%1.1f%%', startangle=140)
        ax.set_title('Spending by Category')
        ax.set_ylabel('')
        plt.tight_layout()
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        plt.close(fig)
        buf.seek(0)
        return 'data:image/png;base64,' + base64.b64encode(buf.read()).decode('utf-8')
    return None

# ── Helper: compute financial summary ─────────────────────────────────────────
def get_summary(df, csv_type):
    if df is None or csv_type != 'transactions':
        return {}
    total_income   = df[df['Amount'] > 0]['Amount'].sum()
    total_expenses = abs(df[df['Amount'] < 0]['Amount'].sum())
    savings        = total_income - total_expenses
    return {
        'total_income':   round(total_income, 2),
        'total_expenses': round(total_expenses, 2),
        'savings':        round(savings, 2),
    }

# ── Helper: call Gemini API securely ──────────────────────────────────────────
def ask_gemini(user_message, budget, df):
    if not GEMINI_API_KEY:
        return "⚠️ Gemini API key is not configured. Please set GEMINI_API_KEY in your .env file."
    try:
        income   = round(df[df['Amount'] > 0]['Amount'].sum(), 2)
        expenses = round(abs(df[df['Amount'] < 0]['Amount'].sum()), 2)
        savings  = round(income - expenses, 2)
        context  = (
            f"You are a helpful personal finance assistant. "
            f"Here is the user's current financial data:\n"
            f"- Total Income: ${income}\n"
            f"- Total Expenses: ${expenses}\n"
            f"- Savings: ${savings}\n"
            f"- Monthly Budget: ${budget}\n\n"
            f"User question: {user_message}"
        )
    except Exception:
        context = f"Monthly Budget: ${budget}\n\nUser question: {user_message}"

    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": GEMINI_API_KEY,
    }
    payload = {
        "contents": [{"role": "user", "parts": [{"text": context}]}]
    }

    try:
        response = requests.post(GEMINI_API_URL, headers=headers, json=payload, timeout=15)
        result   = response.json()
        if "candidates" in result and result["candidates"]:
            return result["candidates"][0]["content"]["parts"][0]["text"]
        elif "error" in result:
            return f"API Error: {result['error'].get('message', 'Unknown error')}"
        else:
            return "No response received from Gemini. Please try again."
    except requests.exceptions.Timeout:
        return "⚠️ Request timed out. The Gemini API took too long to respond. Please try again."
    except requests.exceptions.ConnectionError:
        return "⚠️ Connection error. Please check your internet connection."
    except Exception as e:
        return f"⚠️ Unexpected error: {str(e)}"

# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route('/')
def home():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        user     = User.query.filter_by(email=email).first()
        if not user or not check_password_hash(user.password, password):
            flash('Invalid email or password.', 'error')
            return redirect(url_for('login'))
        login_user(user)
        return redirect(url_for('dashboard'))
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email    = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'error')
            return redirect(url_for('signup'))
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'error')
            return redirect(url_for('signup'))
        new_user = User(
            email    = email,
            password = generate_password_hash(password, method='pbkdf2:sha256')
        )
        db.session.add(new_user)
        db.session.commit()
        login_user(new_user)
        return redirect(url_for('dashboard'))
    return render_template('signup.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    if request.method == 'POST':
        file = request.files.get('file')
        if not file or file.filename == '':
            flash('Please select a file to upload.', 'error')
            return redirect(request.url)
        if not file.filename.lower().endswith('.csv'):
            flash('Only CSV files are accepted.', 'error')
            return redirect(request.url)
        csv_type = request.form.get('csv_type', 'transactions')
        # Use user ID in filename to isolate per-user uploads
        safe_filename = f"user{current_user.id}_{csv_type}.csv"
        filepath      = os.path.join(app.config['UPLOAD_FOLDER'], safe_filename)
        file.save(filepath)
        session['filepath'] = filepath
        session['csv_type'] = csv_type
        flash(f'{csv_type.capitalize()} file uploaded successfully!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('upload.html')

@app.route('/dashboard', methods=['GET', 'POST'])
@login_required
def dashboard():
    filepath = session.get('filepath')
    csv_type = session.get('csv_type', 'transactions')
    if not filepath or not os.path.isfile(filepath):
        flash('Please upload a CSV file first.', 'info')
        return redirect(url_for('upload'))
    try:
        df = pd.read_csv(filepath)
    except Exception:
        flash('Could not read the CSV file. Please re-upload.', 'error')
        return redirect(url_for('upload'))

    summary        = get_summary(df, csv_type)
    plot           = save_plot(df)
    budget         = session.get('budget')
    budget_message = None

    if request.method == 'POST':
        try:
            budget_input    = float(request.form.get('budget'))
            session['budget'] = budget_input
            budget          = budget_input
            if 'total_expenses' in summary and summary['total_expenses'] > budget_input:
                over = round(summary['total_expenses'] - budget_input, 2)
                budget_message = f"⚠️ You exceeded your budget by ${over}."
            else:
                budget_message = f"✅ You are within your budget of ${budget_input}."
        except (TypeError, ValueError):
            budget_message = "⚠️ Invalid budget amount."

    return render_template(
        'dashboard.html',
        data           = df.head(10).to_html(index=False, classes='data-table'),
        summary        = summary,
        plot           = plot,
        budget         = budget,
        budget_message = budget_message,
    )

@app.route('/chat', methods=['GET', 'POST'])
@login_required
def chat():
    filepath = session.get('filepath')
    if not filepath or not os.path.isfile(filepath):
        flash('Please upload a CSV file first.', 'info')
        return redirect(url_for('upload'))
    try:
        df = pd.read_csv(filepath)
    except Exception:
        flash('Could not read the CSV file. Please re-upload.', 'error')
        return redirect(url_for('upload'))

    budget        = session.get('budget', 2000)
    chat_response = None
    user_input    = None

    if request.method == 'POST':
        user_input    = request.form.get('user_input', '').strip()
        if user_input:
            chat_response = ask_gemini(user_input, budget, df)
        else:
            flash('Please type a question first.', 'info')

    return render_template('chat.html', chat_response=chat_response, user_input=user_input)

# ── App entry point ────────────────────────────────────────────────────────────
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    # debug=False in production — use Gunicorn instead
    app.run(debug=os.environ.get('FLASK_ENV') == 'development')
