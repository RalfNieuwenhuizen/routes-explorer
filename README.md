# Routes Explorer

A Docker-based web application for visualizing GPX route files on an interactive map with advanced features like country detection, route sorting, and file management.

## Features

### Map & Visualization
- 🗺️ **Interactive map display** using Leaflet with OpenStreetMap tiles
- 📍 **Automatic GPX parsing** with support for malformed files
- 🎯 **Hover highlighting** - Hover over routes in sidebar or on map to highlight
- 🖱️ **Click to select** - Click route lines to select and scroll to them in sidebar
- 🎨 **Visual feedback** - Selected routes highlighted in green, hovered routes in red

### Route Management
- 📤 **Upload GPX files** - Drag & drop or click to upload new routes
- ⬇️ **Download GPX files** - Download button on each route tile
- 💾 **Smart file handling** - Automatically stores in-memory if routes folder is read-only
- 🔄 **Auto-refresh** - Routes automatically appear after upload

### Route Information
- 📏 **Distance** - Total route distance in kilometers (rounded to whole numbers)
- ⛰️ **Elevation gain** - Total elevation gain in meters (rounded to whole numbers)
- 🌍 **Country detection** - Automatically detects countries along routes
- 🏳️ **Country flags** - Displays flag emojis for each country the route passes through

### Sorting & Organization
- 🔤 **Sort by name** - Alphabetical sorting (A-Z)
- 📏 **Sort by distance** - Longest routes first
- ⛰️ **Sort by elevation** - Highest elevation gain first
- 🌍 **Sort by country** - Grouped by first country alphabetically

### Performance & Caching
- 💾 **SQLite caching** - Routes parsed once, cached for fast loading
- 🗂️ **Local file cache** - GPX files copied to local cache for reliable reading
- 🌐 **Country API caching** - Country lookups cached by coordinates
- ⚡ **Smart API usage** - Sensible number of API calls per route, based on distance

## Setup

1. **Create a routes folder** with your GPX files (optional):
   ```bash
   mkdir routes
   # Copy your GPX files to the routes folder
   ```

2. **Build and run with Docker Compose**:
   ```bash
   docker-compose up --build
   ```

3. **Access the application**:
   Open your browser and navigate to `http://localhost:5000` (or the port configured in docker-compose.yml)

## Usage

### Viewing Routes
- Routes are automatically loaded from the `/routes` folder
- Hover over route names in the sidebar to highlight and zoom to them on the map
- Hover over route lines on the map to highlight them
- Click on route lines to select them and scroll to them in the sidebar
- Use sort buttons to organize routes by different criteria

### Uploading Routes
- Click the upload area or drag & drop GPX files
- Files are automatically parsed and added to the route list
- If the routes folder is read-only, files are stored in memory (with a warning notification)

### Downloading Routes
- Click the ⬇️ button on any route tile to download the GPX file
- Works for both filesystem routes and in-memory uploaded routes

### Country Detection
- Countries are automatically detected along routes
- Detection uses reverse geocoding with smart caching
- API calls are limited: start, end, halfway point, plus one per 50km for routes >200km
- Country flags appear inline with route statistics

## Configuration

### Routes Folder
You can customize the routes folder location by modifying the `volumes` section in `docker-compose.yml`:

```yaml
volumes:
  - /path/to/your/routes:/routes:ro  # Read-only mount
```

### Port
Change the port mapping in `docker-compose.yml`:

```yaml
ports:
  - "5002:5000"  # Host:Container port
```

## Project Structure

```
routes-explorer/
├── app.py              # Flask backend application
├── templates/
│   └── index.html      # Frontend web interface
├── Dockerfile          # Docker image definition
├── docker-compose.yml  # Docker Compose configuration
├── requirements.txt   # Python dependencies
├── .dockerignore       # Docker ignore patterns
├── .gitignore          # Git ignore patterns
└── routes/            # GPX files folder (created by user)
```

## API Endpoints

### Web Interface
- `GET /` - Main web interface with interactive map

### Route Data
- `GET /api/routes` - Get all routes with metadata
  - Returns: JSON with array of routes including name, distance, elevation, countries, flags, points
  - Includes both filesystem routes and in-memory uploaded routes

- `GET /api/routes/<filename>` - Get specific route by filename
  - Returns: JSON with route details including polyline points
  - Handles both filesystem and in-memory routes

### File Management
- `POST /api/upload` - Upload a GPX file
  - Body: multipart/form-data with `file` field
  - Returns: JSON with success status, route data, and storage location (filesystem or memory)
  - Automatically detects write permissions and stores accordingly

- `GET /api/download/<filename>` - Download a GPX file
  - Returns: GPX file as download attachment
  - Works for both filesystem and in-memory routes
  - Properly handles URL encoding of filenames

- `GET /api/upload-status` - Get upload capability status
  - Returns: JSON with write access status and in-memory file count
  - Useful for checking if files will be stored in memory

## Technical Details

### GPX Parsing
- Supports standard GPX 1.1 format
- Handles malformed files (e.g., `<trk>` nested in `<rte>`)
- Falls back to direct XML parsing if gpxpy fails
- Handles missing elevation data gracefully

### Country Detection
- Uses OpenStreetMap Nominatim API for reverse geocoding
- Smart caching at coordinate level (~1km precision)
- Route-level caching to avoid re-detection
- API calls limited to: start, end, halfway, plus 1 per 50km for routes >200km
- Rate limited to 1 request per second

### File Handling
- Automatic local caching of GPX files for reliable reading
- Handles network filesystem issues (e.g., Dropbox) with retry logic
- In-memory storage for uploaded files when routes folder is read-only
- Persistent SQLite database for route metadata and country cache

### Data Storage
- SQLite database stores: route polylines, metadata, country associations
- Local file cache: `/data/gpx_cache` for copied GPX files
- In-memory storage: Temporary storage for uploaded files (lost on restart)
- All data persisted in Docker volume: `routes-data`
