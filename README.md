# 💰 Virtual Finance Assistant

An AI-powered personal finance web app built with Flask and Google Gemini API.

## Features
- Secure login & signup with password hashing
- Upload financial CSV files
- Dashboard with spending charts and summary
- AI chatbot that answers questions about your finances
- API key stored safely in `.env` file (never in code)

---

## Setup Instructions (Step by Step)

### 1. Clone the repository
```bash
git clone https://github.com/your-username/virtual-finance-assistant.git
cd virtual-finance-assistant
```

### 2. Create a virtual environment
```bash
python -m venv venv
```

### 3. Activate the virtual environment
```bash
# On Windows:
venv\Scripts\activate

# On Mac/Linux:
source venv/bin/activate
```
You will see `(venv)` in your terminal — that means it's active.

### 4. Install all dependencies
```bash
pip install -r requirements.txt
```

### 5. Create your .env file
```bash
# Copy the example file
cp .env.example .env
```
Now open `.env` and add your actual values:
```
GEMINI_API_KEY=your_actual_gemini_api_key_here
SECRET_KEY=any_long_random_string_here
FLASK_ENV=development
```
> ⚠️ Never commit the `.env` file to GitHub. It is already in `.gitignore`.

### 6. Run the app
```bash
python app.py
```
Open your browser at: **http://localhost:5000**

---

## Project Structure
```
virtual-finance-assistant/
├── app.py              # Main Flask application
├── requirements.txt    # All Python packages
├── .env                # YOUR secrets (never commit this)
├── .env.example        # Safe template to share on GitHub
├── .gitignore          # Protects secrets & temp files
├── README.md           # This file
├── static/
│   └── styles.css      # All styling
└── templates/
    ├── base.html       # Shared navbar & layout
    ├── login.html
    ├── signup.html
    ├── upload.html
    ├── dashboard.html
    └── chat.html
```

---

## Security Features
- API keys loaded from `.env` using `python-dotenv` — never hardcoded
- Passwords hashed with `pbkdf2:sha256` via Werkzeug
- Per-user file isolation (uploads separated by user ID)
- File type validation (only `.csv` accepted)
- 5MB upload size limit
- API request timeout (15 seconds) with error handling
- Login required on all protected routes

---

## Tech Stack
- **Backend:** Python, Flask, SQLAlchemy, Flask-Login
- **AI:** Google Gemini 2.5 Flash API
- **Data:** Pandas, Matplotlib
- **Security:** python-dotenv, Werkzeug password hashing
- **Database:** SQLite
