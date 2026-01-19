from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from werkzeug.utils import secure_filename
import sqlite3
import os
import gpxpy
import gpxpy.gpx
import json
import math
import time
import errno
import shutil
from datetime import datetime
import requests

app = Flask(__name__)
CORS(app)

ROUTES_FOLDER = os.environ.get('ROUTES_FOLDER', '/routes')
LOCAL_CACHE_FOLDER = '/data/gpx_cache'  # Local cache for copied GPX files
DB_PATH = '/data/routes_cache.db'

# In-memory storage for uploaded files when routes folder is read-only
in_memory_files = {}  # {filename: {'content': bytes, 'upload_time': datetime}}

# Country code to flag emoji mapping
COUNTRY_FLAGS = {
    'AD': '🇦🇩', 'AE': '🇦🇪', 'AF': '🇦🇫', 'AG': '🇦🇬', 'AI': '🇦🇮', 'AL': '🇦🇱', 'AM': '🇦🇲',
    'AO': '🇦🇴', 'AQ': '🇦🇶', 'AR': '🇦🇷', 'AS': '🇦🇸', 'AT': '🇦🇹', 'AU': '🇦🇺', 'AW': '🇦🇼',
    'AX': '🇦🇽', 'AZ': '🇦🇿', 'BA': '🇧🇦', 'BB': '🇧🇧', 'BD': '🇧🇩', 'BE': '🇧🇪', 'BF': '🇧🇫',
    'BG': '🇧🇬', 'BH': '🇧🇭', 'BI': '🇧🇮', 'BJ': '🇧🇯', 'BL': '🇧🇱', 'BM': '🇧🇲', 'BN': '🇧🇳',
    'BO': '🇧🇴', 'BQ': '🇧🇶', 'BR': '🇧🇷', 'BS': '🇧🇸', 'BT': '🇧🇹', 'BV': '🇧🇻', 'BW': '🇧🇼',
    'BY': '🇧🇾', 'BZ': '🇧🇿', 'CA': '🇨🇦', 'CC': '🇨🇨', 'CD': '🇨🇩', 'CF': '🇨🇫', 'CG': '🇨🇬',
    'CH': '🇨🇭', 'CI': '🇨🇮', 'CK': '🇨🇰', 'CL': '🇨🇱', 'CM': '🇨🇲', 'CN': '🇨🇳', 'CO': '🇨🇴',
    'CR': '🇨🇷', 'CU': '🇨🇺', 'CV': '🇨🇻', 'CW': '🇨🇼', 'CX': '🇨🇽', 'CY': '🇨🇾', 'CZ': '🇨🇿',
    'DE': '🇩🇪', 'DJ': '🇩🇯', 'DK': '🇩🇰', 'DM': '🇩🇲', 'DO': '🇩🇴', 'DZ': '🇩🇿', 'EC': '🇪🇨',
    'EE': '🇪🇪', 'EG': '🇪🇬', 'EH': '🇪🇭', 'ER': '🇪🇷', 'ES': '🇪🇸', 'ET': '🇪🇹', 'FI': '🇫🇮',
    'FJ': '🇫🇯', 'FK': '🇫🇰', 'FM': '🇫🇲', 'FO': '🇫🇴', 'FR': '🇫🇷', 'GA': '🇬🇦', 'GB': '🇬🇧',
    'GD': '🇬🇩', 'GE': '🇬🇪', 'GF': '🇬🇫', 'GG': '🇬🇬', 'GH': '🇬🇭', 'GI': '🇬🇮', 'GL': '🇬🇱',
    'GM': '🇬🇲', 'GN': '🇬🇳', 'GP': '🇬🇵', 'GQ': '🇬🇶', 'GR': '🇬🇷', 'GS': '🇬🇸', 'GT': '🇬🇹',
    'GU': '🇬🇺', 'GW': '🇬🇼', 'GY': '🇬🇾', 'HK': '🇭🇰', 'HM': '🇭🇲', 'HN': '🇭🇳', 'HR': '🇭🇷',
    'HT': '🇭🇹', 'HU': '🇭🇺', 'ID': '🇮🇩', 'IE': '🇮🇪', 'IL': '🇮🇱', 'IM': '🇮🇲', 'IN': '🇮🇳',
    'IO': '🇮🇴', 'IQ': '🇮🇶', 'IR': '🇮🇷', 'IS': '🇮🇸', 'IT': '🇮🇹', 'JE': '🇯🇪', 'JM': '🇯🇲',
    'JO': '🇯🇴', 'JP': '🇯🇵', 'KE': '🇰🇪', 'KG': '🇰🇬', 'KH': '🇰🇭', 'KI': '🇰🇮', 'KM': '🇰🇲',
    'KN': '🇰🇳', 'KP': '🇰🇵', 'KR': '🇰🇷', 'KW': '🇰🇼', 'KY': '🇰🇾', 'KZ': '🇰🇿', 'LA': '🇱🇦',
    'LB': '🇱🇧', 'LC': '🇱🇨', 'LI': '🇱🇮', 'LK': '🇱🇰', 'LR': '🇱🇷', 'LS': '🇱🇸', 'LT': '🇱🇹',
    'LU': '🇱🇺', 'LV': '🇱🇻', 'LY': '🇱🇾', 'MA': '🇲🇦', 'MC': '🇲🇨', 'MD': '🇲🇩', 'ME': '🇲🇪',
    'MF': '🇲🇫', 'MG': '🇲🇬', 'MH': '🇲🇭', 'MK': '🇲🇰', 'ML': '🇲🇱', 'MM': '🇲🇲', 'MN': '🇲🇳',
    'MO': '🇲🇴', 'MP': '🇲🇵', 'MQ': '🇲🇶', 'MR': '🇲🇷', 'MS': '🇲🇸', 'MT': '🇲🇹', 'MU': '🇲🇺',
    'MV': '🇲🇻', 'MW': '🇲🇼', 'MX': '🇲🇽', 'MY': '🇲🇾', 'MZ': '🇲🇿', 'NA': '🇳🇦', 'NC': '🇳🇨',
    'NE': '🇳🇪', 'NF': '🇳🇫', 'NG': '🇳🇬', 'NI': '🇳🇮', 'NL': '🇳🇱', 'NO': '🇳🇴', 'NP': '🇳🇵',
    'NR': '🇳🇷', 'NU': '🇳🇺', 'NZ': '🇳🇿', 'OM': '🇴🇲', 'PA': '🇵🇦', 'PE': '🇵🇪', 'PF': '🇵🇫',
    'PG': '🇵🇬', 'PH': '🇵🇭', 'PK': '🇵🇰', 'PL': '🇵🇱', 'PM': '🇵🇲', 'PN': '🇵🇳', 'PR': '🇵🇷',
    'PS': '🇵🇸', 'PT': '🇵🇹', 'PW': '🇵🇼', 'PY': '🇵🇾', 'QA': '🇶🇦', 'RE': '🇷🇪', 'RO': '🇷🇴',
    'RS': '🇷🇸', 'RU': '🇷🇺', 'RW': '🇷🇼', 'SA': '🇸🇦', 'SB': '🇸🇧', 'SC': '🇸🇨', 'SD': '🇸🇩',
    'SE': '🇸🇪', 'SG': '🇸🇬', 'SH': '🇸🇭', 'SI': '🇸🇮', 'SJ': '🇸🇯', 'SK': '🇸🇰', 'SL': '🇸🇱',
    'SM': '🇸🇲', 'SN': '🇸🇳', 'SO': '🇸🇴', 'SR': '🇸🇷', 'SS': '🇸🇸', 'ST': '🇸🇹', 'SV': '🇸🇻',
    'SX': '🇸🇽', 'SY': '🇸🇾', 'SZ': '🇸🇿', 'TC': '🇹🇨', 'TD': '🇹🇩', 'TF': '🇹🇫', 'TG': '🇹🇬',
    'TH': '🇹🇭', 'TJ': '🇹🇯', 'TK': '🇹🇰', 'TL': '🇹🇱', 'TM': '🇹🇲', 'TN': '🇹🇳', 'TO': '🇹🇴',
    'TR': '🇹🇷', 'TT': '🇹🇹', 'TV': '🇹🇻', 'TW': '🇹🇼', 'TZ': '🇹🇿', 'UA': '🇺🇦', 'UG': '🇺🇬',
    'UM': '🇺🇲', 'US': '🇺🇸', 'UY': '🇺🇾', 'UZ': '🇺🇿', 'VA': '🇻🇦', 'VC': '🇻🇨', 'VE': '🇻🇪',
    'VG': '🇻🇬', 'VI': '🇻🇮', 'VN': '🇻🇳', 'VU': '🇻🇺', 'WF': '🇼🇫', 'WS': '🇼🇸', 'YE': '🇾🇪',
    'YT': '🇾🇹', 'ZA': '🇿🇦', 'ZM': '🇿🇲', 'ZW': '🇿🇼'
}

def get_country_flag(country_code):
    """Get flag emoji for country code"""
    return COUNTRY_FLAGS.get(country_code.upper(), '🏳️') if country_code else '🏳️'

def get_country_from_coords(lat, lon, use_cache=True, route_name=None, point_num=None, total_points=None, force_api_call=False, distance_km=None):
    """Get country code from coordinates using reverse geocoding with caching"""
    # Round coordinates to 2 decimal places (~1km precision) for caching
    lat_rounded = int(round(lat * 100))
    lon_rounded = int(round(lon * 100))
    
    distance_str = f" at {distance_km:.1f}km" if distance_km is not None else ""
    log_prefix = f"[{route_name}] Point {point_num}/{total_points}{distance_str}:" if route_name else ""
    
    # Check cache first (unless forced to make API call)
    if use_cache and not force_api_call:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute('SELECT country_code FROM country_cache WHERE lat_rounded = ? AND lon_rounded = ?', 
                      (lat_rounded, lon_rounded))
        result = cursor.fetchone()
        conn.close()
        if result:
            if route_name:
                print(f"{log_prefix} Using cached country {result[0]} for ({lat:.4f}, {lon:.4f})")
            return result[0]
    
    # Use Nominatim API (free, but requires rate limiting)
    print(f"{log_prefix} Making API call for ({lat:.4f}, {lon:.4f})")
    
    try:
        # Rate limit: max 1 request per second
        time.sleep(1)
        url = f"https://nominatim.openstreetmap.org/reverse"
        params = {
            'lat': lat,
            'lon': lon,
            'format': 'json',
            'addressdetails': 1
        }
        headers = {
            'User-Agent': 'RoutesExplorer/1.0'  # Required by Nominatim
        }
        response = requests.get(url, params=params, headers=headers, timeout=5)
        if response.status_code == 200:
            data = response.json()
            address = data.get('address', {})
            country_code = address.get('country_code', '').upper()
            
            if country_code:
                print(f"{log_prefix} API returned country: {country_code} for ({lat:.4f}, {lon:.4f})")
                if use_cache:
                    # Cache the result
                    conn = sqlite3.connect(DB_PATH)
                    cursor = conn.cursor()
                    cursor.execute('''
                        INSERT OR REPLACE INTO country_cache (lat_rounded, lon_rounded, country_code)
                        VALUES (?, ?, ?)
                    ''', (lat_rounded, lon_rounded, country_code))
                    conn.commit()
                    conn.close()
                
                return country_code
            else:
                print(f"{log_prefix} API returned no country code for ({lat:.4f}, {lon:.4f})")
        else:
            print(f"{log_prefix} API call failed with status {response.status_code} for ({lat:.4f}, {lon:.4f})")
    except Exception as e:
        print(f"{log_prefix} Error getting country for ({lat:.4f}, {lon:.4f}): {e}")
    
    return None

def calculate_route_distance(points):
    """Calculate total distance of route in kilometers"""
    if len(points) < 2:
        return 0.0
    
    total_distance = 0.0
    for i in range(len(points) - 1):
        from_point = points[i]
        to_point = points[i + 1]
        lat1, lon1 = math.radians(from_point['lat']), math.radians(from_point['lon'])
        lat2, lon2 = math.radians(to_point['lat']), math.radians(to_point['lon'])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        total_distance += 6371 * c  # Earth radius in km
    
    return total_distance

def find_point_at_distance(points, target_distance_km):
    """Find the point closest to a target distance along the route"""
    if not points or target_distance_km <= 0:
        return 0
    
    cumulative_distance = 0.0
    for i in range(len(points) - 1):
        from_point = points[i]
        to_point = points[i + 1]
        lat1, lon1 = math.radians(from_point['lat']), math.radians(from_point['lon'])
        lat2, lon2 = math.radians(to_point['lat']), math.radians(to_point['lon'])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        segment_distance = 6371 * c
        
        if cumulative_distance + segment_distance >= target_distance_km:
            # Return the point we just passed
            return i + 1
        
        cumulative_distance += segment_distance
    
    # If we haven't reached the target, return the last point
    return len(points) - 1

def detect_route_countries(points, filename, force_refresh=False):
    """Detect countries along a route by sampling points based on distance"""
    if not points:
        return []
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if we already have countries cached for this route
    if not force_refresh:
        cursor.execute('SELECT country_code FROM route_countries WHERE filename = ?', (filename,))
        cached_countries = [row[0] for row in cursor.fetchall()]
        
        if cached_countries:
            conn.close()
            print(f"[{filename}] Using cached countries: {cached_countries}")
            return cached_countries
    
    # Calculate total route distance
    total_distance = calculate_route_distance(points)
    print(f"[{filename}] Route distance: {total_distance:.2f} km")
    
    # Always include start (index 0), halfway, and end (last index)
    api_call_indices = set([0, len(points) - 1])
    
    # Add halfway point
    halfway_distance = total_distance / 2.0
    halfway_index = find_point_at_distance(points, halfway_distance)
    api_call_indices.add(halfway_index)
    
    # If route is longer than 200km, add points every 50km
    if total_distance > 200:
        km_interval = 50.0
        current_distance = km_interval
        while current_distance < total_distance:
            point_index = find_point_at_distance(points, current_distance)
            api_call_indices.add(point_index)
            current_distance += km_interval
    
    api_call_indices = sorted(list(api_call_indices))
    print(f"[{filename}] Will make {len(api_call_indices)} API calls")
    print(f"[{filename}] API call distances: {[calculate_route_distance(points[:idx+1]) if idx > 0 else 0.0 for idx in api_call_indices]}")
    
    countries = set()
    api_call_count = 0
    
    # Make API calls for selected points
    for idx in api_call_indices:
        point = points[idx]
        distance_along_route = calculate_route_distance(points[:idx+1]) if idx > 0 else 0.0
        country_code = get_country_from_coords(
            point['lat'], 
            point['lon'], 
            use_cache=True, 
            route_name=filename, 
            point_num=idx+1, 
            total_points=len(points),
            force_api_call=True,
            distance_km=distance_along_route
        )
        if country_code:
            countries.add(country_code)
        api_call_count += 1
    
    print(f"[{filename}] Made {api_call_count} API calls, detected countries: {sorted(list(countries))}")
    
    # Cache the countries for this route
    if countries:
        for country_code in countries:
            cursor.execute('''
                INSERT OR IGNORE INTO route_countries (filename, country_code)
                VALUES (?, ?)
            ''', (filename, country_code))
        conn.commit()
    
    conn.close()
    
    return sorted(list(countries))

def check_write_permissions(folder_path):
    """Check if we have write permissions on the routes folder"""
    try:
        # Try to create a test file
        test_file = os.path.join(folder_path, '.write_test')
        try:
            with open(test_file, 'w') as f:
                f.write('test')
            os.remove(test_file)
            return True
        except (OSError, IOError, PermissionError):
            return False
    except:
        return False

def init_db():
    """Initialize SQLite database for caching polylines"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    os.makedirs(LOCAL_CACHE_FOLDER, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Create table if it doesn't exist
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS routes (
            filename TEXT PRIMARY KEY,
            polyline TEXT NOT NULL,
            name TEXT,
            distance REAL,
            elevation_gain REAL,
            source_mtime REAL,
            cached_mtime REAL,
            in_memory INTEGER DEFAULT 0
        )
    ''')
    
    # Migrate existing database: add new columns if they don't exist
    cursor.execute("PRAGMA table_info(routes)")
    columns = [row[1] for row in cursor.fetchall()]
    
    if 'source_mtime' not in columns:
        try:
            cursor.execute('ALTER TABLE routes ADD COLUMN source_mtime REAL')
        except sqlite3.OperationalError:
            pass  # Column might already exist in some cases
    
    if 'cached_mtime' not in columns:
        try:
            cursor.execute('ALTER TABLE routes ADD COLUMN cached_mtime REAL')
        except sqlite3.OperationalError:
            pass  # Column might already exist in some cases
    
    if 'in_memory' not in columns:
        try:
            cursor.execute('ALTER TABLE routes ADD COLUMN in_memory INTEGER DEFAULT 0')
        except sqlite3.OperationalError:
            pass  # Column might already exist in some cases
    
    # Create table for country lookups cache
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS country_cache (
            lat_rounded INTEGER,
            lon_rounded INTEGER,
            country_code TEXT,
            PRIMARY KEY (lat_rounded, lon_rounded)
        )
    ''')
    
    # Create table for route countries
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS route_countries (
            filename TEXT,
            country_code TEXT,
            PRIMARY KEY (filename, country_code)
        )
    ''')
    
    conn.commit()
    conn.close()

def copy_file_to_cache(source_path, cache_path, max_retries=5, retry_delay=1.5):
    """Copy file from source (e.g., Dropbox) to local cache with retry logic"""
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                time.sleep(retry_delay * attempt)
            else:
                time.sleep(0.3)  # Small initial delay
            
            # Manual chunked copy with retry for each chunk
            with open(source_path, 'rb') as src:
                with open(cache_path, 'wb') as dst:
                    while True:
                        chunk_retries = 3
                        chunk = None
                        for chunk_attempt in range(chunk_retries):
                            try:
                                chunk = src.read(8192)  # 8KB chunks
                                break
                            except OSError as e:
                                if (e.errno == errno.EDEADLK or e.errno == 35) and chunk_attempt < chunk_retries - 1:
                                    time.sleep(0.5)
                                    continue
                                raise
                        
                        if not chunk:
                            break
                        dst.write(chunk)
            
            # Successfully copied
            return True
            
        except OSError as e:
            if (e.errno == errno.EDEADLK or e.errno == 35) and attempt < max_retries - 1:
                # Remove partial file if it exists
                if os.path.exists(cache_path):
                    try:
                        os.unlink(cache_path)
                    except:
                        pass
                continue  # Retry
            raise
        except Exception as e:
            if attempt < max_retries - 1:
                # Remove partial file if it exists
                if os.path.exists(cache_path):
                    try:
                        os.unlink(cache_path)
                    except:
                        pass
                continue
            raise
    
    return False

def get_cached_file_path(filename):
    """Get the local cache path for a GPX file"""
    # Sanitize filename for filesystem
    safe_filename = filename.replace('/', '_').replace('\\', '_')
    return os.path.join(LOCAL_CACHE_FOLDER, safe_filename)

def ensure_file_cached(filename):
    """Ensure GPX file is copied to local cache. Returns cache path if successful."""
    source_path = os.path.join(ROUTES_FOLDER, filename)
    cache_path = get_cached_file_path(filename)
    
    # Check if source file exists
    source_exists = False
    source_mtime = None
    for attempt in range(3):
        try:
            if attempt > 0:
                time.sleep(0.2 * attempt)
            source_exists = os.path.exists(source_path)
            if source_exists:
                source_mtime = os.path.getmtime(source_path)
                break
        except OSError as e:
            if (e.errno == errno.EDEADLK or e.errno == 35) and attempt < 2:
                continue
            raise
    
    if not source_exists:
        return None
    
    # Check if cache file exists and is up to date
    cache_exists = os.path.exists(cache_path)
    cache_mtime = os.path.getmtime(cache_path) if cache_exists else None
    
    # Copy if cache doesn't exist or source is newer
    if not cache_exists or (source_mtime and source_mtime > cache_mtime):
        print(f"Copying {filename} to local cache...")
        if copy_file_to_cache(source_path, cache_path):
            return cache_path
        else:
            return None
    
    return cache_path

def read_file_with_retry(file_path, max_retries=3, retry_delay=0.5):
    """Read file from local cache (should be fast and reliable)"""
    # Since we're reading from local cache, this should be much more reliable
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                time.sleep(retry_delay * attempt)
            
            with open(file_path, 'rb') as f:
                content = f.read()
            
            # Try to decode as UTF-8, fallback to latin-1 if needed
            try:
                return content.decode('utf-8')
            except UnicodeDecodeError:
                return content.decode('latin-1')
        
        except Exception as e:
            if attempt < max_retries - 1:
                continue
            raise
    
    return None

def parse_gpx_to_polyline(gpx_file_path):
    """Parse GPX file and convert to polyline format"""
    try:
        # Read file content from local cache (should be fast)
        gpx_content = read_file_with_retry(gpx_file_path)
        if gpx_content is None:
            return None
        
        points = []
        total_distance = 0
        elevation_gain = 0
        last_elevation = None
        
        # First, try direct XML parsing (handles malformed files better)
        # Check if file has malformed structure (trk inside rte)
        has_malformed_structure = '<rte>' in gpx_content and '<trk>' in gpx_content and gpx_content.find('<rte>') < gpx_content.find('<trk>')
        
        if has_malformed_structure:
            # Use XML parsing directly for malformed files
            try:
                import xml.etree.ElementTree as ET
                root = ET.fromstring(gpx_content.encode('utf-8'))
                
                def strip_ns(tag):
                    if '}' in tag:
                        return tag.split('}')[1]
                    return tag
                
                # Find all trkpt elements regardless of structure
                for elem in root.iter():
                    tag = strip_ns(elem.tag)
                    if tag == 'trkpt':
                        lat = elem.get('lat')
                        lon = elem.get('lon')
                        if lat and lon:
                            try:
                                lat = float(lat)
                                lon = float(lon)
                                
                                ele = None
                                for child in elem:
                                    child_tag = strip_ns(child.tag)
                                    if child_tag == 'ele':
                                        try:
                                            if child.text and child.text.strip():
                                                ele = float(child.text)
                                            # Note: ele can be 0, which is valid but might indicate missing data
                                            break
                                        except (ValueError, TypeError):
                                            pass
                                
                                points.append({
                                    'lat': lat,
                                    'lon': lon
                                })
                                # Handle elevation: 0 is a valid value, but we still track it
                                if ele is not None:
                                    if last_elevation is not None and ele > last_elevation:
                                        elevation_gain += ele - last_elevation
                                    last_elevation = ele
                            except (ValueError, TypeError):
                                continue
            except Exception as xml_error:
                print(f"Direct XML parsing failed, trying gpxpy: {xml_error}")
                # Fall through to gpxpy parsing
        
        # If XML parsing didn't work or file structure looks normal, try gpxpy
        if not points:
            try:
                # Parse GPX from string content
                gpx = gpxpy.parse(gpx_content)
                
                # Try to get points from tracks first
                for track in gpx.tracks:
                    for segment in track.segments:
                        for point in segment.points:
                            points.append({
                                'lat': point.latitude,
                                'lon': point.longitude
                            })
                            # Handle elevation: 0 is a valid value, check for None explicitly
                            # gpxpy may return 0.0 for <ele>0</ele> or None if missing
                            if point.elevation is not None:
                                if last_elevation is not None and point.elevation > last_elevation:
                                    elevation_gain += point.elevation - last_elevation
                                last_elevation = point.elevation
                
                # If no points from tracks, try routes
                if not points:
                    for route in gpx.routes:
                        for point in route.points:
                            points.append({
                                'lat': point.latitude,
                                'lon': point.longitude
                            })
                            # Handle elevation: 0 is a valid value, check for None explicitly
                            # gpxpy may return 0.0 for <ele>0</ele> or None if missing
                            if point.elevation is not None:
                                if last_elevation is not None and point.elevation > last_elevation:
                                    elevation_gain += point.elevation - last_elevation
                                last_elevation = point.elevation
            except Exception as gpxpy_error:
                print(f"gpxpy parsing failed: {gpxpy_error}")
        
        # If still no points, try parsing XML directly for malformed files
        if not points:
            try:
                import xml.etree.ElementTree as ET
                import re
                
                # Handle XML namespaces properly - ElementTree has issues with default namespaces
                # So we'll use a workaround: remove namespace declarations temporarily
                # or use iter() which works better with namespaces
                root = ET.fromstring(gpx_content.encode('utf-8'))
                
                # Define namespace (GPX 1.1)
                gpx_ns = 'http://www.topografix.com/GPX/1/1'
                namespaces = {'gpx': gpx_ns}
                
                # Function to strip namespace from tag
                def strip_ns(tag):
                    # Remove namespace prefix if present
                    if '}' in tag:
                        return tag.split('}')[1]
                    return tag
                
                # Try multiple strategies to find trkpt elements
                trkpts = []
                
                # Strategy 1: Try with explicit namespace
                try:
                    trkpts = root.findall('.//gpx:trkpt', namespaces)
                except:
                    pass
                
                # Strategy 2: Try without namespace (for files without namespace)
                if not trkpts:
                    try:
                        trkpts = root.findall('.//trkpt')
                    except:
                        pass
                
                # Strategy 3: Use iter() to find all elements and filter by tag name
                # This works even with default namespaces
                if not trkpts:
                    for elem in root.iter():
                        tag = strip_ns(elem.tag)
                        if tag == 'trkpt':
                            trkpts.append(elem)
                
                # Strategy 4: Find by checking if 'trkpt' is in the tag (handles any namespace format)
                if not trkpts:
                    for elem in root.iter():
                        if 'trkpt' in elem.tag.lower() or elem.tag.endswith('trkpt'):
                            trkpts.append(elem)
                
                print(f"Found {len(trkpts)} track points via XML fallback")
                
                for trkpt in trkpts:
                    lat = trkpt.get('lat')
                    lon = trkpt.get('lon')
                    if lat and lon:
                        try:
                            lat = float(lat)
                            lon = float(lon)
                            
                            ele = None
                            # Try to find elevation element
                            for child in trkpt:
                                child_tag = strip_ns(child.tag)
                                if child_tag == 'ele':
                                    try:
                                        if child.text and child.text.strip():
                                            ele = float(child.text)
                                        # Note: ele can be 0, which is valid but might indicate missing data
                                        break
                                    except (ValueError, TypeError):
                                        pass
                            
                            points.append({
                                'lat': lat,
                                'lon': lon
                            })
                            # Handle elevation: 0 is a valid value, but we still track it
                            if ele is not None:
                                if last_elevation is not None and ele > last_elevation:
                                    elevation_gain += ele - last_elevation
                                last_elevation = ele
                        except (ValueError, TypeError) as e:
                            print(f"Error parsing trkpt coordinates: {e}")
                            continue
            except Exception as xml_error:
                print(f"XML fallback parsing also failed: {xml_error}")
                import traceback
                traceback.print_exc()
        
        # If still no points found, return None
        if not points:
            print(f"No track points found in GPX file {gpx_file_path}")
            return None
        
        # Calculate total distance using Haversine formula
        for i in range(len(points) - 1):
            from_point = points[i]
            to_point = points[i + 1]
            lat1, lon1 = math.radians(from_point['lat']), math.radians(from_point['lon'])
            lat2, lon2 = math.radians(to_point['lat']), math.radians(to_point['lon'])
            dlat = lat2 - lat1
            dlon = lon2 - lon1
            a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
            c = 2 * math.asin(math.sqrt(a))
            total_distance += 6371 * c  # Earth radius in km
        
        return {
            'points': points,
            'distance': round(total_distance),
            'elevation_gain': round(elevation_gain)
        }
    except Exception as e:
        print(f"Error parsing GPX file {gpx_file_path}: {e}")
        import traceback
        traceback.print_exc()
        return None

def get_or_cache_route(filename, is_in_memory=False):
    """Get route from cache or parse and cache it"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if file is in memory
    if is_in_memory or filename in in_memory_files:
        # Check if route is cached
        cursor.execute('''
            SELECT polyline, name, distance, elevation_gain 
            FROM routes 
            WHERE filename = ? AND in_memory = 1
        ''', (filename,))
        result = cursor.fetchone()
        
        if result:
            polyline, name, distance, elevation_gain = result
            # Get countries for this route
            countries = detect_route_countries(json.loads(polyline), filename)
            country_flags = [get_country_flag(cc) for cc in countries]
            conn.close()
            return {
                'filename': filename,
                'name': name or filename,
                'points': json.loads(polyline),
                'distance': distance,
                'elevation_gain': elevation_gain,
                'in_memory': True,
                'countries': countries,
                'country_flags': country_flags
            }
        
        # Parse from in-memory file
        if filename in in_memory_files:
            file_data = in_memory_files[filename]
            # Write to temp file for parsing
            temp_file = os.path.join(LOCAL_CACHE_FOLDER, f'temp_{filename}')
            with open(temp_file, 'wb') as f:
                f.write(file_data['content'])
            
            route_data = parse_gpx_to_polyline(temp_file)
            os.remove(temp_file)  # Clean up temp file
            
            if route_data:
                name = filename.replace('.gpx', '').replace('_', ' ').replace('-', ' ')
                cursor.execute('''
                    INSERT OR REPLACE INTO routes 
                    (filename, polyline, name, distance, elevation_gain, in_memory)
                    VALUES (?, ?, ?, ?, ?, 1)
                ''', (filename, json.dumps(route_data['points']), name, 
                      route_data['distance'], route_data['elevation_gain']))
                conn.commit()
                
                # Get countries for this route
                countries = detect_route_countries(route_data['points'], filename)
                country_flags = [get_country_flag(cc) for cc in countries]
                conn.close()
                
                return {
                    'filename': filename,
                    'name': name,
                    'points': route_data['points'],
                    'distance': route_data['distance'],
                    'elevation_gain': route_data['elevation_gain'],
                    'in_memory': True,
                    'countries': countries,
                    'country_flags': country_flags
                }
        
        conn.close()
        return None
    
    # Get source file mtime to check if we need to re-parse
    source_path = os.path.join(ROUTES_FOLDER, filename)
    source_mtime = None
    for attempt in range(3):
        try:
            if attempt > 0:
                time.sleep(0.2 * attempt)
            if os.path.exists(source_path):
                source_mtime = os.path.getmtime(source_path)
                break
        except OSError as e:
            if (e.errno == errno.EDEADLK or e.errno == 35) and attempt < 2:
                continue
            raise
    
    if source_mtime is None:
        conn.close()
        return None
    
    # Check if route is cached and up to date
    # Handle NULL source_mtime for old records (treat as needing update)
    cursor.execute('''
        SELECT polyline, name, distance, elevation_gain, source_mtime 
        FROM routes 
        WHERE filename = ? AND (source_mtime = ? OR source_mtime IS NULL)
    ''', (filename, source_mtime))
    result = cursor.fetchone()
    
    if result:
        polyline, name, distance, elevation_gain, db_source_mtime = result
        # If source_mtime matches, return cached result
        if db_source_mtime == source_mtime:
            # Get countries for this route
            countries = detect_route_countries(json.loads(polyline), filename)
            country_flags = [get_country_flag(cc) for cc in countries]
            conn.close()
            return {
                'filename': filename,
                'name': name or filename,
                'points': json.loads(polyline),
                'distance': distance,
                'elevation_gain': elevation_gain,
                'countries': countries,
                'country_flags': country_flags
            }
        # If source_mtime is NULL or different, we'll re-parse below
    
    # Ensure file is copied to local cache first
    cache_path = ensure_file_cached(filename)
    if not cache_path:
        conn.close()
        print(f"Failed to cache file: {filename}")
        return None
    
    # Parse from local cache (much more reliable)
    route_data = parse_gpx_to_polyline(cache_path)
    if route_data:
        name = filename.replace('.gpx', '').replace('_', ' ').replace('-', ' ')
        cache_mtime = os.path.getmtime(cache_path)
        
        cursor.execute('''
            INSERT OR REPLACE INTO routes 
            (filename, polyline, name, distance, elevation_gain, source_mtime, cached_mtime, in_memory)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0)
        ''', (filename, json.dumps(route_data['points']), name, route_data['distance'], 
              route_data['elevation_gain'], source_mtime, cache_mtime))
        conn.commit()
        
        # Get countries for this route
        countries = detect_route_countries(route_data['points'], filename)
        country_flags = [get_country_flag(cc) for cc in countries]
        conn.close()
        
        return {
            'filename': filename,
            'name': name,
            'points': route_data['points'],
            'distance': route_data['distance'],
            'elevation_gain': route_data['elevation_gain'],
            'countries': countries,
            'country_flags': country_flags
        }
    
    conn.close()
    return None

@app.route('/')
def index():
    """Serve the main page"""
    return render_template('index.html')

@app.route('/api/routes')
def get_routes():
    """Get all routes"""
    routes = []
    
    # Get routes from filesystem
    folder_exists = False
    for attempt in range(3):
        try:
            folder_exists = os.path.exists(ROUTES_FOLDER)
            if folder_exists:
                break
        except OSError as e:
            if e.errno == errno.EDEADLK or e.errno == 35:
                if attempt < 2:
                    time.sleep(0.2 * (attempt + 1))
                    continue
            raise
    
    if folder_exists:
        # List directory with retry
        filenames = []
        for attempt in range(3):
            try:
                filenames = os.listdir(ROUTES_FOLDER)
                break
            except OSError as e:
                if e.errno == errno.EDEADLK or e.errno == 35:
                    if attempt < 2:
                        time.sleep(0.2 * (attempt + 1))
                        continue
                raise
        
        for filename in filenames:
            if filename.lower().endswith('.gpx'):
                route = get_or_cache_route(filename)
                if route:
                    routes.append(route)
    
    # Add in-memory routes
    for filename in in_memory_files.keys():
        route = get_or_cache_route(filename, is_in_memory=True)
        if route:
            routes.append(route)
    
    return jsonify({'routes': routes})

@app.route('/api/routes/<filename>')
def get_route(filename):
    """Get a specific route by filename"""
    is_in_memory = filename in in_memory_files
    route = get_or_cache_route(filename, is_in_memory=is_in_memory)
    if route:
        return jsonify(route)
    return jsonify({'error': 'Route not found'}), 404

@app.route('/api/download/<path:filename>')
def download_gpx(filename):
    """Download a GPX file"""
    from flask import Response, send_file
    import urllib.parse
    
    # Decode filename in case it's URL encoded
    filename = urllib.parse.unquote(filename)
    
    # Check if file is in memory
    if filename in in_memory_files:
        file_data = in_memory_files[filename]
        response = Response(
            file_data['content'],
            mimetype='application/gpx+xml',
            headers={
                'Content-Disposition': f'attachment; filename="{filename}"'
            }
        )
        return response
    
    # Try to get file from routes folder
    file_path = os.path.join(ROUTES_FOLDER, filename)
    
    # Check if file exists with retry
    file_exists = False
    for attempt in range(3):
        try:
            if attempt > 0:
                time.sleep(0.2 * attempt)
            file_exists = os.path.exists(file_path)
            if file_exists:
                break
        except OSError as e:
            if (e.errno == errno.EDEADLK or e.errno == 35) and attempt < 2:
                continue
            raise
    
    if file_exists:
        try:
            # Use send_file for better handling of large files
            return send_file(
                file_path,
                mimetype='application/gpx+xml',
                as_attachment=True,
                download_name=filename
            )
        except Exception as e:
            print(f"Error reading file {file_path}: {e}")
            return jsonify({'error': f'Failed to read file: {str(e)}'}), 500
    
    return jsonify({'error': 'File not found'}), 404

@app.route('/api/upload', methods=['POST'])
def upload_gpx():
    """Upload one or more GPX files"""
    # Support both 'file' (single) and 'files' (multiple) for backward compatibility
    files = request.files.getlist('files')
    if not files or len(files) == 0:
        # Fallback to single file for backward compatibility
        single_file = request.files.get('file')
        if single_file and single_file.filename:
            files = [single_file]
        else:
            return jsonify({'error': 'No files provided'}), 400
    
    # Filter to only GPX files
    gpx_files = [f for f in files if f.filename and f.filename.lower().endswith('.gpx')]
    if not gpx_files:
        return jsonify({'error': 'No GPX files provided'}), 400
    
    # Check if we have write permissions
    has_write_access = check_write_permissions(ROUTES_FOLDER)
    
    results = []
    
    for file in gpx_files:
        filename = secure_filename(file.filename)
        result = {
            'filename': filename,
            'success': False,
            'error': None,
            'route': None,
            'in_memory': False
        }
        
        try:
            if has_write_access:
                # Save to routes folder
                try:
                    file_path = os.path.join(ROUTES_FOLDER, filename)
                    file.save(file_path)
                    # Parse and cache the route
                    route = get_or_cache_route(filename)
                    if route:
                        result['success'] = True
                        result['route'] = route
                        result['in_memory'] = False
                    else:
                        result['error'] = 'Failed to parse GPX file'
                except Exception as e:
                    result['error'] = f'Failed to save file: {str(e)}'
            else:
                # Store in memory
                file_content = file.read()
                in_memory_files[filename] = {
                    'content': file_content,
                    'upload_time': datetime.now().isoformat()
                }
                # Parse and cache the route
                route = get_or_cache_route(filename, is_in_memory=True)
                if route:
                    result['success'] = True
                    result['route'] = route
                    result['in_memory'] = True
                else:
                    # Remove from memory if parsing failed
                    if filename in in_memory_files:
                        del in_memory_files[filename]
                    result['error'] = 'Failed to parse GPX file'
        except Exception as e:
            result['error'] = f'Unexpected error: {str(e)}'
        
        results.append(result)
    
    # Return results for all files
    success_count = sum(1 for r in results if r['success'])
    return jsonify({
        'success': success_count > 0,
        'results': results,
        'summary': {
            'total': len(results),
            'successful': success_count,
            'failed': len(results) - success_count
        }
    }), 200 if success_count > 0 else 400

@app.route('/api/upload-status', methods=['GET'])
def upload_status():
    """Get status of upload capability"""
    has_write_access = check_write_permissions(ROUTES_FOLDER)
    in_memory_count = len(in_memory_files)
    return jsonify({
        'has_write_access': has_write_access,
        'in_memory_files_count': in_memory_count,
        'in_memory_files': list(in_memory_files.keys()) if in_memory_count > 0 else []
    })

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
