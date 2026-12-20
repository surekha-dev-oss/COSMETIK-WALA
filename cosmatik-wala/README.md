# Cosmetik Wala - Full Stack Cosmetics Shop

Frontend: HTML + CSS + JavaScript (static/)
Backend : Python only (app.py) - standard library + SQLite, nothing to install.

## Run
    python3 app.py
Open http://localhost:8000  (change port: PORT=5000 python3 app.py)

## Features
- Sign up / login / logout (hashed passwords, secure session cookie)
- 44 products in 14 categories: sunscreen, foundation, lipstick, lip liner, kajal,
  mascara, eyeliner, eyeshadow, blush, highlighter, concealer, compact, primer, nail polish
- Search, category filter, sorting, product detail page
- Wishlist (heart button), cart, checkout (COD / UPI / Card demo), order history

## Add or change products
Edit the CATALOG list at the top of app.py, delete cosmetik.db, run again.
