# 🐓 PoultryHub — India's Poultry Marketplace

A full-stack web application connecting poultry farmers, buyers, and delivery partners across India.

## Tech Stack
- **Backend:** Python / Flask
- **Database:** SQLite via Flask-SQLAlchemy
- **Frontend:** HTML5, CSS3, Bootstrap 5, Bootstrap Icons
- **Auth:** Phone OTP verification + password login
- **File Uploads:** Werkzeug secure_filename

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the app
python app.py

# 3. Open browser
http://localhost:5000
```

## Demo Login Credentials

| Role     | Phone      | Password    |
|----------|------------|-------------|
| Admin    | 9000000000 | admin123    |
| Farmer   | 9111111111 | farmer123   |
| Buyer    | 9777777777 | buyer123    |
| Delivery | 9888888888 | delivery123 |

## Pages

| Page                  | URL                      |
|-----------------------|--------------------------|
| Home                  | /                        |
| Farmers Directory     | /farmers                 |
| Farmer Profile        | /farmer/profile/<id>     |
| Farmer Registration   | /register/farmer         |
| Buyer Registration    | /register/buyer          |
| Delivery Registration | /register/delivery       |
| Farmer Dashboard      | /farmer/dashboard        |
| Delivery Dashboard    | /delivery/dashboard      |
| Admin Panel           | /admin                   |
| Place Order           | /order/<listing_id>      |
| Contact               | /contact                 |
| Login                 | /login                   |

## Features

### Farmers
- Free registration with phone OTP verification
- Dashboard: listings, orders, ratings, settings
- Add/update chicken listings with images
- Set delivery availability, charge, and radius
- Assign delivery partners to orders

### Buyers
- Search farmers by location, state, district
- View farmer profiles with ratings and reviews
- Place orders (pickup or delivery)
- Call & WhatsApp buttons on profiles
- Rate and review farmers

### Delivery Partners
- Register and get approved by admin
- View and manage assigned deliveries
- Accept/reject delivery requests
- Mark orders as delivered

### Admin Panel
- Approve/reject farmers and delivery partners
- View all listings, orders, and reviews
- Remove fake/spam listings
- Mark reviews as fake (removes from ratings)

## Project Structure

```
poultryhub/
├── app.py                  # Main Flask application
├── requirements.txt        # Python dependencies
├── README.md               # This file
├── instance/
│   └── poultryhub.db       # SQLite database (auto-created)
├── static/
│   ├── css/style.css       # Main stylesheet
│   ├── js/main.js          # JavaScript
│   └── images/uploads/     # User-uploaded images
└── templates/
    ├── base.html            # Base template with nav/footer
    ├── home.html            # Landing page
    ├── register.html        # Unified registration form
    ├── login.html           # Login page
    ├── verify_otp.html      # OTP verification
    ├── farmer_dashboard.html
    ├── delivery_dashboard.html
    ├── farmers_directory.html
    ├── farmer_profile.html
    ├── order.html
    ├── admin.html
    └── contact.html
```

## Future Roadmap
- Mobile app (React Native / Flutter)
- Real SMS OTP integration (Twilio/MSG91)
- Google Maps integration for GPS search
- Payment gateway integration (Razorpay)
- Push notifications
- Multi-language support (Hindi, Telugu, Tamil, etc.)
