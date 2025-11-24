# app.py
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from flask_wtf import FlaskForm
from wtforms import StringField, SelectField, TextAreaField, IntegerField, PasswordField, SubmitField
from wtforms.validators import DataRequired, NumberRange, Length, EqualTo
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from pathlib import Path

# Initialize app
app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'  # Change in real deployment
app.config['DATABASE'] = Path('instance/site.db')

# Ensure instance folder exists
Path('instance').mkdir(exist_ok=True)

# Flask-Login setup
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# User model
class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    conn.close()
    if user:
        return User(user['id'], user['username'])
    return None

# Forms
class RegisterForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=20)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=6)])
    submit = SubmitField('Register')

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class GameForm(FlaskForm):
    title = StringField('Game Title', validators=[DataRequired()])
    platform = SelectField('Platform', choices=[
        ('PC', 'PC'),
        ('PS5', 'PlayStation 5'),
        ('Xbox', 'Xbox'),
        ('Switch', 'Nintendo Switch'),
        ('Mobile', 'Mobile'),
        ('Other', 'Other')
    ], validators=[DataRequired()])
    status = SelectField('Status', choices=[
        ('played', 'Played'),
        ('playing', 'Playing'),
        ('plan', 'Plan to Play')
    ], validators=[DataRequired()])
    rating = IntegerField('Rating (1-5)', validators=[NumberRange(min=1, max=5)])
    notes = TextAreaField('Notes (Optional)')

# Initialize database
def init_db():
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    ''')
    conn.execute('''
        CREATE TABLE IF NOT EXISTS games (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            platform TEXT NOT NULL,
            status TEXT NOT NULL,
            rating INTEGER,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
    ''')
    conn.commit()
    conn.close()

# Routes
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        try:
            conn = sqlite3.connect(app.config['DATABASE'])
            hashed_pw = generate_password_hash(form.password.data)
            conn.execute('INSERT INTO users (username, password_hash) VALUES (?, ?)',
                         (form.username.data, hashed_pw))
            conn.commit()
            conn.close()
            flash('Account created! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already taken.', 'danger')
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.row_factory = sqlite3.Row
        user = conn.execute('SELECT * FROM users WHERE username = ?', (form.username.data,)).fetchone()
        conn.close()
        if user and check_password_hash(user['password_hash'], form.password.data):
            login_user(User(user['id'], user['username']))
            return redirect(url_for('dashboard'))
        flash('Invalid username or password.', 'danger')
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    games = conn.execute('SELECT * FROM games WHERE user_id = ? ORDER BY created_at DESC',
                         (current_user.id,)).fetchall()
    conn.close()

    # Group by status
    played = [g for g in games if g['status'] == 'played']
    playing = [g for g in games if g['status'] == 'playing']
    plan = [g for g in games if g['status'] == 'plan']

    return render_template('dashboard.html', played=played, playing=playing, plan=plan)

@app.route('/game/add', methods=['GET', 'POST'])
@login_required
def add_game():
    form = GameForm()
    if form.validate_on_submit():
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.execute('''
            INSERT INTO games (user_id, title, platform, status, rating, notes)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (current_user.id, form.title.data, form.platform.data,
              form.status.data, form.rating.data or None, form.notes.data))
        conn.commit()
        conn.close()
        flash('Game added!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('game_form.html', form=form, title="Add Game")

@app.route('/game/<int:game_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_game(game_id):
    # Fetch game
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    game = conn.execute('SELECT * FROM games WHERE id = ? AND user_id = ?',
                        (game_id, current_user.id)).fetchone()
    conn.close()
    if not game:
        flash('Game not found.', 'danger')
        return redirect(url_for('dashboard'))

    form = GameForm()
    if request.method == 'GET':
        form.title.data = game['title']
        form.platform.data = game['platform']
        form.status.data = game['status']
        form.rating.data = game['rating']
        form.notes.data = game['notes']

    if form.validate_on_submit():
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.execute('''
            UPDATE games SET title = ?, platform = ?, status = ?, rating = ?, notes = ?
            WHERE id = ? AND user_id = ?
        ''', (form.title.data, form.platform.data, form.status.data,
              form.rating.data or None, form.notes.data, game_id, current_user.id))
        conn.commit()
        conn.close()
        flash('Game updated!', 'success')
        return redirect(url_for('dashboard'))
    return render_template('game_form.html', form=form, title="Edit Game")

@app.route('/game/<int:game_id>/delete', methods=['POST'])
@login_required
def delete_game(game_id):
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.execute('DELETE FROM games WHERE id = ? AND user_id = ?', (game_id, current_user.id))
    conn.commit()
    conn.close()
    flash('Game deleted.', 'info')
    return redirect(url_for('dashboard'))

# Run
if __name__ == '__main__':
    init_db()
    app.run(debug=True)