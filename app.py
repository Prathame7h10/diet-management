from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime
import os
import uuid
from werkzeug.security import generate_password_hash, check_password_hash

# --- Configuration ---
app = Flask(__name__)
# IMPORTANT: Enables CORS for frontend development running on a different port/host
CORS(app) 

# Configure SQLAlchemy (using SQLite for persistent, single-file storage)
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
# The database file will be created in the same directory as app.py
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'nutritrack.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- Database Models ---

# NEW: User model for authentication
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # This is the unique ID we'll use to link all other data
    user_id = db.Column(db.String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)

    def to_dict(self):
        return {'id': self.id, 'user_id': self.user_id, 'username': self.username}

class UserGoals(db.Model):
    # This document stores the user's daily macro and calorie targets
    # user_id is now the foreign key from the User model
    user_id = db.Column(db.String(36), primary_key=True) 
    calories = db.Column(db.Integer, default=2000)
    protein = db.Column(db.Integer, default=30) # %
    carbs = db.Column(db.Integer, default=45)   # %
    fat = db.Column(db.Integer, default=25)     # %

    def to_dict(self):
        return {'calories': self.calories, 'protein': self.protein, 'carbs': self.carbs, 'fat': self.fat}

class UserProfile(db.Model):
    # This document stores personal user information
    user_id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String, default="Guest User")
    age = db.Column(db.Integer, default=30)
    height = db.Column(db.Integer, default=175) # cm
    restrictions = db.Column(db.String, default="None")

    def to_dict(self):
        return {'name': self.name, 'age': self.age, 'height': self.height, 'restrictions': self.restrictions}

class DailyLog(db.Model):
    # This collection stores every food item logged by the user
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=False)
    date = db.Column(db.String, nullable=False) # YYYY-MM-DD
    meal = db.Column(db.String, nullable=False)
    food = db.Column(db.String, nullable=False)
    quantity = db.Column(db.Float, nullable=False)
    calories = db.Column(db.Float, nullable=False)
    protein = db.Column(db.Float, nullable=False)
    carbs = db.Column(db.Float, nullable=False)
    fat = db.Column(db.Float, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'meal': self.meal,
            'food': self.food,
            'quantity': self.quantity,
            'calories': self.calories,
            'protein': self.protein,
            'carbs': self.carbs,
            'fat': self.fat,
            'date': self.date
        }

class WeightHistory(db.Model):
    # This collection stores the user's weight log entries
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.String(36), nullable=False)
    date = db.Column(db.String, nullable=False) # YYYY-MM-DD
    weight = db.Column(db.Float, nullable=False) # kg/lb

    def to_dict(self):
        return {'id': self.id, 'date': self.date, 'weight': self.weight}

# --- API Endpoints ---

# NEW: Registration Endpoint
@app.route('/api/register', methods=['POST'])
def register_user():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"message": "Username and password are required"}), 400

    if User.query.filter_by(username=username).first():
        return jsonify({"message": "Username already exists"}), 409 # 409 Conflict

    hashed_password = generate_password_hash(password, method='pbkdf2:sha256')
    new_user = User(username=username, password_hash=hashed_password)
    
    db.session.add(new_user)
    db.session.commit()

    # Log the user in by returning their new user_id and a mock token
    return jsonify({
        "message": "User registered successfully",
        "user_id": new_user.user_id,
        "token": f"mock-jwt-token-for-{new_user.user_id}" # Demo token
    }), 201

# NEW: Login Endpoint
@app.route('/api/login', methods=['POST'])
def login_user():
    data = request.json
    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({"message": "Username and password are required"}), 400

    user = User.query.filter_by(username=username).first()

    if not user:
        return jsonify({"message": "Invalid username or password"}), 401 # 401 Unauthorized

    if check_password_hash(user.password_hash, password):
        # Successful login
        return jsonify({
            "message": "Login successful",
            "user_id": user.user_id,
            "token": f"mock-jwt-token-for-{user.user_id}" # Demo token
        }), 200
    else:
        # Invalid password
        return jsonify({"message": "Invalid username or password"}), 401

# --- Existing Data Endpoints (No changes needed) ---

# Goal Setting (GET/POST)
@app.route('/api/goals/<user_id>', methods=['GET', 'POST'])
def handle_goals(user_id):
    if request.method == 'POST':
        data = request.json
        goals = UserGoals.query.get(user_id)
        if goals is None:
            # Create default goals for a new user
            goals = UserGoals(user_id=user_id)
            db.session.add(goals)
        
        goals.calories = data.get('calories', goals.calories)
        goals.protein = data.get('protein', goals.protein)
        goals.carbs = data.get('carbs', goals.carbs)
        goals.fat = data.get('fat', goals.fat)
        
        db.session.commit()
        return jsonify(goals.to_dict()), 200
    
    # GET request
    goals = UserGoals.query.get(user_id)
    if goals:
        return jsonify(goals.to_dict()), 200
    else:
        # Return default goal if none is set
        return jsonify(calories=2000, protein=30, carbs=45, fat=25), 200

# Daily Log (GET all, POST new)
@app.route('/api/log/<user_id>', methods=['GET', 'POST'])
def handle_daily_log(user_id):
    today = datetime.now().strftime('%Y-%m-%d')

    if request.method == 'POST':
        data = request.json
        if not all(k in data for k in ['meal', 'food', 'quantity', 'calories', 'protein', 'carbs', 'fat']):
            return jsonify({"message": "Missing required food log fields"}), 400

        log = DailyLog(
            user_id=user_id,
            date=today,
            meal=data['meal'],
            food=data['food'],
            quantity=data['quantity'],
            calories=data['calories'],
            protein=data['protein'],
            carbs=data['carbs'],
            fat=data['fat']
        )
        db.session.add(log)
        db.session.commit()
        return jsonify(log.to_dict()), 201

    # GET request: Fetch today's log entries for the specific user
    logs = DailyLog.query.filter_by(user_id=user_id, date=today).all()
    
    # Sort by meal type for frontend display consistency
    sorted_logs = sorted(logs, key=lambda x: x.meal)
    return jsonify([log.to_dict() for log in sorted_logs]), 200

# Daily Log (DELETE single entry)
@app.route('/api/log/<int:log_id>', methods=['DELETE'])
def delete_daily_log(log_id):
    # Security note: In a real app, you'd also check if this log_id
    # belongs to the authenticated user before deleting.
    log = DailyLog.query.get(log_id)
    if log is None:
        return jsonify({"message": "Log not found"}), 404
    
    db.session.delete(log)
    db.session.commit()
    return jsonify({"message": "Log deleted successfully"}), 200

# Profile (GET/POST)
@app.route('/api/profile/<user_id>', methods=['GET', 'POST'])
def handle_profile(user_id):
    if request.method == 'POST':
        data = request.json
        profile = UserProfile.query.get(user_id)
        if profile is None:
            profile = UserProfile(user_id=user_id)
            db.session.add(profile)
        
        profile.name = data.get('name', profile.name)
        profile.age = data.get('age', profile.age)
        profile.height = data.get('height', profile.height)
        profile.restrictions = data.get('restrictions', profile.restrictions)
        
        db.session.commit()
        return jsonify(profile.to_dict()), 200

    profile = UserProfile.query.get(user_id)
    if profile:
        return jsonify(profile.to_dict()), 200
    else:
        # Create a default profile if one doesn't exist
        profile = UserProfile(user_id=user_id)
        db.session.add(profile)
        db.session.commit()
        return jsonify(profile.to_dict()), 200

# Weight History (GET all, POST new)
@app.route('/api/weight/<user_id>', methods=['GET', 'POST'])
def handle_weight_history(user_id):
    if request.method == 'POST':
        data = request.json
        if not all(k in data for k in ['weight', 'date']):
            return jsonify({"message": "Missing required weight fields"}), 400
        
        entry = WeightHistory(
            user_id=user_id,
            date=data['date'],
            weight=data['weight']
        )
        db.session.add(entry)
        db.session.commit()
        return jsonify(entry.to_dict()), 201
    
    # GET request: Fetch all weight entries for the user
    history = WeightHistory.query.filter_by(user_id=user_id).order_by(WeightHistory.date.desc()).all()
    return jsonify([h.to_dict() for h in history]), 200

# --- Initialization and Run ---
if __name__ == '__main__':
    with app.app_context():
        # Create database tables if they don't exist
        db.create_all()
    # To run this file, save it as app.py and execute: python app.py
    # The application will run on http://127.0.0.1:5000/
    app.run(debug=True)
