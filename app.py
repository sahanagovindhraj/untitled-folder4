from flask import Flask, render_template, request, jsonify, session, send_from_directory
import os
import json
import math
from datetime import datetime
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'campus-nav-secret-key-change-in-production'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs('templates', exist_ok=True)

# Data files
LOCATIONS_FILE = 'campus_locations.json'

# In-memory storage
user_favorites = {}
user_history = {}
active_navigations = {}

# Default locations
DEFAULT_LOCATIONS = {
    "campus_name": "College Campus",
    "campus_map": None,
    "created_date": datetime.now().isoformat(),
    "locations": []
}

def load_locations():
    """Load locations from JSON file"""
    if os.path.exists(LOCATIONS_FILE):
        try:
            with open(LOCATIONS_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading locations: {e}")
            return DEFAULT_LOCATIONS
    return DEFAULT_LOCATIONS

def save_locations(data):
    """Save locations to JSON file"""
    try:
        with open(LOCATIONS_FILE, 'w') as f:
            json.dump(data, f, indent=4)
    except Exception as e:
        print(f"Error saving locations: {e}")

def calculate_distance(x1, y1, x2, y2):
    """Calculate Euclidean distance between two points"""
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)

def get_user_id():
    """Get or create user session ID"""
    if 'user_id' not in session:
        session['user_id'] = datetime.now().strftime("%Y%m%d%H%M%S%f")
    return session['user_id']

def get_direction_arrow(dx, dy):
    """Get arrow emoji based on direction"""
    if abs(dx) > abs(dy):
        return '➡️' if dx > 0 else '⬅️'
    else:
        return '⬇️' if dy > 0 else '⬆️'

def get_direction_text(dx, dy):
    """Get direction text based on coordinates"""
    if abs(dx) > abs(dy):
        return 'RIGHT' if dx > 0 else 'LEFT'
    else:
        return 'DOWN' if dy > 0 else 'UP'

# ============================================
# MAIN ROUTES
# ============================================

@app.route('/')
def index():
    """Main navigation page"""
    return render_template('index.html')

@app.route('/map-builder')
def map_builder():
    """Map builder page"""
    return render_template('map_builder.html')

@app.route('/favorites')
def favorites_page():
    """Favorites page"""
    return render_template('favorites.html')

@app.route('/history')
def history_page():
    """History page"""
    return render_template('history.html')

# ============================================
# FILE UPLOAD ROUTES
# ============================================

@app.route('/api/upload-map', methods=['POST'])
def upload_map():
    """Upload campus map image"""
    if 'campusFile' not in request.files:
        return jsonify({"success": False, "error": "No file uploaded"}), 400
    
    file = request.files['campusFile']
    if file.filename == '':
        return jsonify({"success": False, "error": "No file selected"}), 400
    
    try:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        data = load_locations()
        data['campus_map'] = filename
        data['map_uploaded_at'] = datetime.now().isoformat()
        save_locations(data)
        
        return jsonify({
            "success": True,
            "message": "Campus map uploaded successfully",
            "filename": filename
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/campus-map')
def get_campus_map():
    """Get current campus map"""
    data = load_locations()
    return jsonify({
        "success": True,
        "campus_map": data.get('campus_map'),
        "campus_name": data.get('campus_name', 'College Campus')
    })

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Serve uploaded files"""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# ============================================
# USER MANAGEMENT ROUTES
# ============================================

@app.route('/api/user', methods=['POST'])
def save_user():
    """Save user information"""
    try:
        data = request.json
        
        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400
            
        name = data.get('name', '').strip()
        department = data.get('department', '').strip()
        
        if not name or not department:
            return jsonify({"success": False, "error": "Name and department required"}), 400
        
        user_id = get_user_id()
        session['user_name'] = name
        session['user_department'] = department
        session['start_position'] = data.get('startPosition', {'x': 450, 'y': 300})
        
        return jsonify({
            "success": True,
            "user_id": user_id,
            "name": name,
            "department": department,
            "message": "User saved successfully"
        })
    except Exception as e:
        print(f"Error saving user: {str(e)}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/user')
def get_user():
    """Get current user information"""
    return jsonify({
        "success": True,
        "user_id": session.get('user_id'),
        "name": session.get('user_name'),
        "department": session.get('user_department'),
        "start_position": session.get('start_position', {'x': 450, 'y': 300})
    })

# ============================================
# LOCATION MANAGEMENT ROUTES
# ============================================

@app.route('/api/locations', methods=['GET'])
def get_locations():
    """Get all locations with optional search"""
    try:
        data = load_locations()
        search = request.args.get('search', '').lower()
        
        locations = data.get('locations', [])
        
        if search:
            locations = [
                loc for loc in locations 
                if search in loc['name'].lower() or search in loc['type'].lower()
            ]
        
        return jsonify(locations)
    except Exception as e:
        print(f"Error getting locations: {e}")
        return jsonify([])

@app.route('/api/locations', methods=['POST'])
def add_location():
    """Add new location"""
    try:
        location_data = request.json
        data = load_locations()
        
        # Generate new ID
        new_id = max([loc['id'] for loc in data['locations']], default=0) + 1
        
        location = {
            "id": new_id,
            "name": location_data.get('name'),
            "type": location_data.get('type'),
            "description": location_data.get('description', ''),
            "phone": location_data.get('phone', ''),
            "hours": location_data.get('hours', ''),
            "x": int(location_data.get('x')),
            "y": int(location_data.get('y')),
            "lat": float(location_data.get('lat', 0)),
            "lng": float(location_data.get('lng', 0))
        }
        
        data['locations'].append(location)
        save_locations(data)
        
        return jsonify({
            "success": True,
            "message": "Location added successfully",
            "location": location
        }), 201
    except Exception as e:
        print(f"Error adding location: {e}")
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/locations/<int:location_id>', methods=['PUT'])
def update_location(location_id):
    """Update existing location"""
    try:
        location_data = request.json
        data = load_locations()
        
        for loc in data['locations']:
            if loc['id'] == location_id:
                loc.update(location_data)
                save_locations(data)
                return jsonify({
                    "success": True,
                    "message": "Location updated successfully",
                    "location": loc
                })
        
        return jsonify({"success": False, "error": "Location not found"}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/locations/<int:location_id>', methods=['DELETE'])
def delete_location(location_id):
    """Delete location"""
    try:
        data = load_locations()
        original_count = len(data['locations'])
        data['locations'] = [loc for loc in data['locations'] if loc['id'] != location_id]
        
        if len(data['locations']) < original_count:
            save_locations(data)
            return jsonify({
                "success": True,
                "message": "Location deleted successfully"
            })
        
        return jsonify({"success": False, "error": "Location not found"}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 400

@app.route('/api/location/<int:location_id>')
def get_location(location_id):
    """Get single location by ID"""
    try:
        data = load_locations()
        location = next((loc for loc in data['locations'] if loc['id'] == location_id), None)
        
        if location:
            return jsonify({"success": True, "location": location})
        return jsonify({"success": False, "error": "Location not found"}), 404
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================
# NAVIGATION ROUTES
# ============================================

@app.route('/api/navigate/start', methods=['POST'])
def start_navigation():
    """Start navigation to destination"""
    try:
        req_data = request.json
        dest_id = req_data.get('destination_id')
        current_x = int(req_data.get('current_x', 450))
        current_y = int(req_data.get('current_y', 300))
        
        data = load_locations()
        destination = next((loc for loc in data['locations'] if loc['id'] == dest_id), None)
        
        if not destination:
            return jsonify({"success": False, "error": "Destination not found"}), 404
        
        # Calculate navigation data
        dx = destination['x'] - current_x
        dy = destination['y'] - current_y
        distance = calculate_distance(current_x, current_y, destination['x'], destination['y'])
        
        steps = max(1, int(distance / 30))
        eta_minutes = max(1, int(steps * 0.5))
        
        direction_text = get_direction_text(dx, dy)
        direction_arrow = get_direction_arrow(dx, dy)
        
        # Add to history
        user_id = get_user_id()
        if user_id not in user_history:
            user_history[user_id] = []
        
        history_entry = {
            'location': destination,
            'timestamp': datetime.now().isoformat(),
            'date': datetime.now().strftime("%B %d, %Y %I:%M %p")
        }
        user_history[user_id].insert(0, history_entry)
        user_history[user_id] = user_history[user_id][:50]  # Keep last 50
        
        # Store active navigation
        nav_id = f"{user_id}_{dest_id}_{datetime.now().timestamp()}"
        active_navigations[nav_id] = {
            'destination': destination,
            'start_x': current_x,
            'start_y': current_y,
            'current_x': current_x,
            'current_y': current_y,
            'started_at': datetime.now().isoformat()
        }
        
        return jsonify({
            "success": True,
            "destination": destination,
            "distance": round(distance, 2),
            "steps": steps,
            "remaining_steps": steps,
            "eta_minutes": eta_minutes,
            "direction": direction_text,
            "direction_arrow": direction_arrow,
            "nav_id": nav_id,
            "current_x": current_x,
            "current_y": current_y
        })
    except Exception as e:
        print(f"Error starting navigation: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/navigate/move', methods=['POST'])
def move_navigation():
    """Move in navigation"""
    try:
        req_data = request.json
        nav_id = req_data.get('nav_id')
        direction = req_data.get('direction')
        
        if nav_id not in active_navigations:
            return jsonify({"success": False, "error": "Navigation not found"}), 404
        
        nav = active_navigations[nav_id]
        step = 30
        
        # Update position based on direction
        if direction == 'UP':
            nav['current_y'] = max(0, nav['current_y'] - step)
        elif direction == 'DOWN':
            nav['current_y'] = min(600, nav['current_y'] + step)
        elif direction == 'LEFT':
            nav['current_x'] = max(0, nav['current_x'] - step)
        elif direction == 'RIGHT':
            nav['current_x'] = min(900, nav['current_x'] + step)
        
        dest = nav['destination']
        remaining_distance = calculate_distance(
            nav['current_x'], nav['current_y'],
            dest['x'], dest['y']
        )
        
        dx = dest['x'] - nav['current_x']
        dy = dest['y'] - nav['current_y']
        
        remaining_steps = max(0, int(remaining_distance / 30))
        eta_minutes = max(0, int(remaining_steps * 0.5))
        arrived = remaining_distance < 30
        
        return jsonify({
            "success": True,
            "current_x": nav['current_x'],
            "current_y": nav['current_y'],
            "remaining_distance": round(remaining_distance, 2),
            "remaining_steps": remaining_steps,
            "eta_minutes": eta_minutes,
            "direction": get_direction_text(dx, dy),
            "direction_arrow": get_direction_arrow(dx, dy),
            "arrived": arrived
        })
    except Exception as e:
        print(f"Error moving in navigation: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/navigate/stop', methods=['POST'])
def stop_navigation():
    """Stop navigation"""
    try:
        req_data = request.json
        nav_id = req_data.get('nav_id')
        
        if nav_id in active_navigations:
            del active_navigations[nav_id]
        
        return jsonify({"success": True, "message": "Navigation stopped"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================
# FAVORITES ROUTES
# ============================================

@app.route('/api/favorites')
def get_favorites():
    """Get user favorites"""
    user_id = get_user_id()
    return jsonify(user_favorites.get(user_id, []))

@app.route('/api/favorites/add', methods=['POST'])
def add_favorite():
    """Add location to favorites"""
    try:
        req_data = request.json
        location_id = req_data.get('location_id')
        
        data = load_locations()
        location = next((loc for loc in data['locations'] if loc['id'] == location_id), None)
        
        if not location:
            return jsonify({"success": False, "error": "Location not found"}), 404
        
        user_id = get_user_id()
        if user_id not in user_favorites:
            user_favorites[user_id] = []
        
        if not any(fav['id'] == location_id for fav in user_favorites[user_id]):
            user_favorites[user_id].append(location)
            return jsonify({"success": True, "message": "Added to favorites"})
        
        return jsonify({"success": False, "message": "Already in favorites"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/api/favorites/remove', methods=['POST'])
def remove_favorite():
    """Remove location from favorites"""
    try:
        req_data = request.json
        location_id = req_data.get('location_id')
        user_id = get_user_id()
        
        if user_id in user_favorites:
            user_favorites[user_id] = [
                fav for fav in user_favorites[user_id] 
                if fav['id'] != location_id
            ]
            return jsonify({"success": True, "message": "Removed from favorites"})
        
        return jsonify({"success": False, "message": "Not in favorites"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================
# HISTORY ROUTES
# ============================================

@app.route('/api/history')
def get_history():
    """Get navigation history"""
    user_id = get_user_id()
    return jsonify(user_history.get(user_id, []))

@app.route('/api/history/clear', methods=['POST'])
def clear_history():
    """Clear navigation history"""
    try:
        user_id = get_user_id()
        if user_id in user_history:
            user_history[user_id] = []
        return jsonify({"success": True, "message": "History cleared"})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================
# STATISTICS ROUTES
# ============================================

@app.route('/api/stats')
def get_stats():
    """Get campus statistics"""
    try:
        data = load_locations()
        locations = data.get('locations', [])
        
        stats = {
            'total_locations': len(locations),
            'by_type': {}
        }
        
        for loc in locations:
            loc_type = loc['type']
            stats['by_type'][loc_type] = stats['by_type'].get(loc_type, 0) + 1
        
        return jsonify({"success": True, "stats": stats})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

# ============================================
# ERROR HANDLERS
# ============================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({"success": False, "error": "Resource not found"}), 404

@app.errorhandler(500)
def internal_error(error):
    return jsonify({"success": False, "error": "Internal server error"}), 500

# ============================================
# MAIN
# ============================================

if __name__ == '__main__':
    print("=" * 60)
    print("AR Campus Navigation System v2.0")
    print("=" * 60)
    print("\n🚀 Server starting on http://localhost:5000")
    print("\n📍 Available routes:")
    print("  Main App:        http://localhost:5000/")
    print("  Map Builder:     http://localhost:5000/map-builder")
    print("  Favorites:       http://localhost:5000/favorites")
    print("  History:         http://localhost:5000/history")
    print("\n✨ New Feature: Custom Starting Position!")
    print("\n⌨️  Press CTRL+C to stop the server")
    print("=" * 60)
    print()
    
    app.run(debug=True, host='0.0.0.0', port=5001)
