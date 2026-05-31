# ToolRent — Equipment Rental Manager

## Project Structure
```
toolrent/
├── app.py               ← All your Python: routes, models, logic
├── requirements.txt     ← Python packages needed
├── templates/
│   ├── base.html        ← Master layout (navbar, styles)
│   ├── dashboard.html   ← Home page
│   ├── equipment/
│   │   ├── list.html    ← View all equipment
│   │   ├── add.html     ← Add new equipment
│   │   └── edit.html    ← Edit equipment
│   └── bookings/
│       ├── list.html    ← View all bookings
│       └── new.html     ← Create a booking
└── toolrent.db          ← Auto-created SQLite database (after first run)
```

## Setup & Run

### Step 1: Install dependencies
```bash
pip install -r requirements.txt
```

### Step 2: Run the app
```bash
python app.py
```

### Step 3: Open in browser
```
http://127.0.0.1:5000
```

That's it. The database file (toolrent.db) is created automatically on first run.

## What you can do
- Add / Edit / Delete equipment with categories, quantities, and daily rates
- Create bookings with automatic availability checking
- Mark bookings as returned or cancelled
- Dashboard shows active bookings and items due today
- Search equipment by name
- Filter bookings by status (active / returned / cancelled)
- Live cost preview when creating a booking
