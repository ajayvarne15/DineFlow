from flask import send_file
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet
import os
import json
import qrcode
import uuid
from flask import Flask
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    flash,
    url_for,
    session
)

from flask_mysqldb import MySQL
from MySQLdb.cursors import DictCursor

import config

app = Flask(__name__)

app.secret_key = "dineflow_secret_key"
from functools import wraps

def login_required(role=None):

    def decorator(f):

        @wraps(f)
        def decorated_function(*args, **kwargs):

            if "username" not in session:
                flash("Please login first!")
                return redirect("/login")

            if role and session.get("role") != role:
                flash("Access Denied!")
                return redirect("/login")

            return f(*args, **kwargs)

        return decorated_function

    return decorator

# ----------------------------
# MySQL Configuration
# ----------------------------

app.config["MYSQL_HOST"] = config.MYSQL_HOST
app.config["MYSQL_USER"] = config.MYSQL_USER
app.config["MYSQL_PASSWORD"] = config.MYSQL_PASSWORD
app.config["MYSQL_DB"] = config.MYSQL_DB

mysql = MySQL(app)

# ----------------------------
# Upload Folder
# ----------------------------

UPLOAD_FOLDER = "static/images"

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)

# ----------------------------
# Helper Functions
# ----------------------------

def get_cursor():
    return mysql.connection.cursor(DictCursor)


def execute_query(query, values=None):

    cur = mysql.connection.cursor()

    if values:
        cur.execute(query, values)
    else:
        cur.execute(query)

    mysql.connection.commit()

    return cur


def close_cursor(cur):
    if cur:
        cur.close()
# ----------------------------
# Customer Menu
# ----------------------------

@app.route("/")
def home():

    cur = mysql.connection.cursor(DictCursor)

    cur.execute("SELECT * FROM menu ORDER BY category,name")

    foods = cur.fetchall()

    cur.close()

    return render_template("menu.html", foods=foods)

# ----------------------------
# Checkout
# ----------------------------

# ============================
# CHECKOUT
# ============================

@app.route("/checkout")
def checkout():

    return render_template("checkout.html")

# ----------------------------
# Success
# ----------------------------

# ============================
# SAVE ORDER
# ============================
@app.route("/success", methods=["POST"])
def success():

    customer = request.form["customer"]
    mobile = request.form["mobile"]
    table = request.form["table"]
    note = request.form["note"]

    total = request.form.get("total", "0")

    if total == "":
        total = "0"

    payment_method = request.form["payment_method"]

    cart_data = request.form.get("cart_data", "{}")
    cart = json.loads(cart_data)

    # ----------------------------
    # Save Customer Order
    # ----------------------------

    cur = execute_query(
        """
        INSERT INTO customer_orders
        (
            customer_name,
            mobile,
            table_number,
            special_note,
            order_total,
            payment_method
        )
        VALUES
        (%s,%s,%s,%s,%s,%s)
        """,
        (
            customer,
            mobile,
            table,
            note,
            total,
            payment_method
        )
    )

    order_id = cur.lastrowid

    # ----------------------------
    # Generate Transaction ID
    # ----------------------------

    transaction_id = str(uuid.uuid4())[:12].upper()

    # ----------------------------
    # Save Payment
    # ----------------------------

    execute_query(
        """
        INSERT INTO payments
        (
            order_id,
            customer_name,
            amount,
            payment_method,
            payment_status,
            transaction_id
        )
        VALUES
        (%s,%s,%s,%s,%s,%s)
        """,
        (
            order_id,
            customer,
            total,
            payment_method,
            "Paid",
            transaction_id
        )
    )

    # ----------------------------
    # Save Ordered Food Items
    # ----------------------------

    for food_name, item in cart.items():

        execute_query(
            """
            INSERT INTO order_items
            (
                order_id,
                food_id,
                food_name,
                quantity,
                price,
                subtotal
            )
            VALUES
            (%s,%s,%s,%s,%s,%s)
            """,
            (
                order_id,
                0,
                food_name,
                item["qty"],
                item["price"],
                item["qty"] * item["price"]
            )
        )

    flash("Order Placed Successfully!")

    return render_template("success.html")
@app.route("/admin")
def admin():

    if "username" not in session:
        return redirect("/login")

    cur = mysql.connection.cursor(DictCursor)

    # -----------------------------
    # Menu Items
    # -----------------------------
    cur.execute("SELECT * FROM menu ORDER BY category, name")
    foods = cur.fetchall()

    # -----------------------------
    # Dashboard Cards
    # -----------------------------
    cur.execute("SELECT COUNT(*) AS total_foods FROM menu")
    total_foods = cur.fetchone()["total_foods"]

    cur.execute("SELECT COUNT(DISTINCT category) AS total_categories FROM menu")
    total_categories = cur.fetchone()["total_categories"]

    cur.execute("SELECT COUNT(*) AS total_orders FROM customer_orders")
    total_orders = cur.fetchone()["total_orders"]

    cur.execute("""
        SELECT IFNULL(SUM(order_total),0) AS revenue
        FROM customer_orders
    """)
    revenue = cur.fetchone()["revenue"]

    # -----------------------------
    # Order Status
    # -----------------------------
    cur.execute("""
        SELECT COUNT(*) AS pending
        FROM customer_orders
        WHERE status='Pending'
    """)
    pending = cur.fetchone()["pending"]

    cur.execute("""
        SELECT COUNT(*) AS preparing
        FROM customer_orders
        WHERE status='Preparing'
    """)
    preparing = cur.fetchone()["preparing"]

    cur.execute("""
        SELECT COUNT(*) AS ready
        FROM customer_orders
        WHERE status='Ready'
    """)
    ready = cur.fetchone()["ready"]

    # -----------------------------
    # Today's Revenue
    # -----------------------------
    cur.execute("""
        SELECT IFNULL(SUM(order_total),0) AS today_revenue
        FROM customer_orders
        WHERE DATE(created_at)=CURDATE()
    """)

    today_revenue = cur.fetchone()["today_revenue"]

    # -----------------------------
    # Today's Orders
    # -----------------------------
    cur.execute("""
        SELECT COUNT(*) AS today_orders
        FROM customer_orders
        WHERE DATE(created_at)=CURDATE()
    """)
    today_orders = cur.fetchone()["today_orders"]

    # -----------------------------
    # Average Order
    # -----------------------------
    cur.execute("""
        SELECT IFNULL(AVG(order_total),0) AS average_order
        FROM customer_orders
    """)
    average_order = round(cur.fetchone()["average_order"], 2)

    # -----------------------------
    # Latest Orders
    # -----------------------------
    cur.execute("""
        SELECT *
        FROM customer_orders
        ORDER BY created_at DESC
        LIMIT 5
    """)
    latest_orders = cur.fetchall()

    # -----------------------------
    # Low Stock Items
    # -----------------------------
    cur.execute("""
        SELECT *
        FROM inventory
        WHERE quantity <= minimum_stock
        ORDER BY quantity ASC
    """)
    low_stock = cur.fetchall()

    # -----------------------------
    # Top Selling Foods
    # -----------------------------
    cur.execute("""
        SELECT
            food_name,
            SUM(quantity) AS total_sold
        FROM order_items
        GROUP BY food_name
        ORDER BY total_sold DESC
        LIMIT 5
    """)
    top_foods = cur.fetchall()
    cur.execute("SELECT * FROM restaurant_settings LIMIT 1")
    settings = cur.fetchone()
    cur.close()

    return render_template(
    "admin.html",
    foods=foods,
    total_foods=total_foods,
    total_categories=total_categories,
    total_orders=total_orders,
    revenue=revenue,
    pending=pending,
    preparing=preparing,
    ready=ready,
    today_revenue=today_revenue,
    today_orders=today_orders,
    average_order=average_order,
    settings=settings
)
# ----------------------------
# Add Food
# ----------------------------

@app.route("/add_food", methods=["POST"])
def add_food():

    name = request.form["name"]
    category = request.form["category"]
    price = request.form["price"]

    image = request.files["image"]

    filename = ""

    if image and image.filename != "":

        filename = image.filename

        image.save(os.path.join(UPLOAD_FOLDER, filename))

    cur = mysql.connection.cursor()

    cur.execute(
        """
        INSERT INTO menu(name,category,price,image)
        VALUES(%s,%s,%s,%s)
        """,
        (name, category, price, filename)
    )

    mysql.connection.commit()

    cur.close()

    flash("Food Added Successfully!")

    return redirect("/admin")

# ----------------------------
# Delete Food
# ----------------------------

@app.route("/delete_food/<int:id>")
def delete_food(id):

    cur = mysql.connection.cursor()

    cur.execute(
        "DELETE FROM menu WHERE id=%s",
        (id,)
    )

    mysql.connection.commit()

    cur.close()

    flash("Food Deleted Successfully!")

    return redirect("/admin")

# ----------------------------
# Run Server
# ----------------------------
@app.route("/kitchen")
def kitchen():

    if "username" not in session:
        return redirect("/login")
    cur = mysql.connection.cursor(DictCursor)

    cur.execute("""
        SELECT *
        FROM customer_orders
        ORDER BY created_at DESC
    """)

    orders = cur.fetchall()

    cur.close()

    return render_template("kitchen.html", orders=orders)
@app.route("/update_status/<int:id>/<status>")
def update_status(id, status):

    cur = mysql.connection.cursor()

    cur.execute("""
        UPDATE customer_orders
        SET status=%s
        WHERE id=%s
    """, (status, id))

    mysql.connection.commit()

    cur.close()

    flash("Order Updated Successfully!")

    return redirect("/kitchen")
@app.route("/orders")
def orders():

    if "username" not in session:
        return redirect("/login")


    cur = mysql.connection.cursor(DictCursor)

    cur.execute("""
        SELECT *
        FROM customer_orders
        ORDER BY created_at DESC
    """)

    orders = cur.fetchall()

    cur.close()

    return render_template(
        "orders.html",
        orders=orders
    )
@app.route("/order/<int:order_id>")
def order_details(order_id):

    cur = mysql.connection.cursor(DictCursor)

    # Get order information
    cur.execute("""
        SELECT *
        FROM customer_orders
        WHERE id=%s
    """, (order_id,))

    order = cur.fetchone()

    # Get all food items in this order
    cur.execute("""
        SELECT *
        FROM order_items
        WHERE order_id=%s
    """, (order_id,))

    items = cur.fetchall()

    cur.close()

    return render_template(
        "order_details.html",
        order=order,
        items=items
    )
# ============================
# HOME PAGE
# ============================


# ============================
# EDIT FOOD
# ============================

@app.route("/edit_food/<int:id>", methods=["GET", "POST"])
def edit_food(id):

    cur = get_cursor()

    if request.method == "POST":

        name = request.form["name"]
        category = request.form["category"]
        price = request.form["price"]

        cur.execute("""
            UPDATE menu
            SET
                name=%s,
                category=%s,
                price=%s
            WHERE id=%s
        """, (
            name,
            category,
            price,
            id
        ))

        mysql.connection.commit()

        close_cursor(cur)

        flash("Food Updated Successfully!")

        return redirect("/admin")

    cur.execute(
        "SELECT * FROM menu WHERE id=%s",
        (id,)
    )

    food = cur.fetchone()

    close_cursor(cur)

    return render_template(
        "edit_food.html",
        food=food
    )
@app.route("/invoice/<int:order_id>")
def invoice(order_id):

    cur = get_cursor()

    # Get Order Details
    cur.execute("""
        SELECT *
        FROM customer_orders
        WHERE id=%s
    """, (order_id,))

    order = cur.fetchone()

    # If order doesn't exist
    if not order:
        flash("Order not found!")
        close_cursor(cur)
        return redirect("/orders")

    # Get Ordered Items
    cur.execute("""
        SELECT *
        FROM order_items
        WHERE order_id=%s
    """, (order_id,))

    items = cur.fetchall()

    close_cursor(cur)

    subtotal = float(order["order_total"])
    gst = round(subtotal * 0.05, 2)
    grand_total = round(subtotal + gst, 2)

    return render_template(
        "invoice.html",
        order=order,
        items=items,
        subtotal=subtotal,
        gst=gst,
        grand_total=grand_total
    )
@app.route("/download_invoice/<int:order_id>")
def download_invoice(order_id):

    cur = get_cursor()

    # Get Order
    cur.execute("""
        SELECT *
        FROM customer_orders
        WHERE id=%s
    """, (order_id,))

    order = cur.fetchone()

    if not order:
        flash("Order not found!")
        close_cursor(cur)
        return redirect("/orders")

    # Get Items
    cur.execute("""
        SELECT *
        FROM order_items
        WHERE order_id=%s
    """, (order_id,))

    items = cur.fetchall()

    close_cursor(cur)

    pdf_path = f"invoices/Invoice_{order_id}.pdf"

    doc = SimpleDocTemplate(pdf_path)

    styles = getSampleStyleSheet()

    elements = []

    elements.append(Paragraph("<b>DineFlow Restaurant</b>", styles["Title"]))
    elements.append(Paragraph(f"Invoice #{order_id}", styles["Heading2"]))
    elements.append(Paragraph(f"Customer : {order['customer_name']}", styles["BodyText"]))
    elements.append(Paragraph(f"Mobile : {order['mobile']}", styles["BodyText"]))
    elements.append(Paragraph(f"Table : {order['table_number']}", styles["BodyText"]))
    elements.append(Paragraph("<br/>", styles["BodyText"]))

    data = [["Food", "Qty", "Price", "Subtotal"]]

    for item in items:

        data.append([
            item["food_name"],
            item["quantity"],
            f"₹{item['price']}",
            f"₹{item['subtotal']}"
        ])

    table = Table(data)

    table.setStyle(TableStyle([

        ("BACKGROUND", (0,0), (-1,0), colors.green),
        ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("GRID", (0,0), (-1,-1), 1, colors.black),
        ("BACKGROUND", (0,1), (-1,-1), colors.beige),
        ("ALIGN", (0,0), (-1,-1), "CENTER"),
        ("BOTTOMPADDING", (0,0), (-1,0), 10)

    ]))

    elements.append(table)

    elements.append(Paragraph("<br/>", styles["BodyText"]))
    elements.append(
        Paragraph(
            f"<b>Grand Total : ₹{order['order_total']}</b>",
            styles["Heading2"]
        )
    )

    doc.build(elements)

    return send_file(
        pdf_path,
        as_attachment=True
    )
# ============================
# INVENTORY
# ============================

@app.route("/inventory")
def inventory():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    cur.execute("""
        SELECT *
        FROM inventory
        ORDER BY item_name
    """)

    items = cur.fetchall()

    close_cursor(cur)

    return render_template(
        "inventory.html",
        items=items
    )
# ============================
# ADD INVENTORY
# ============================

@app.route("/add_inventory", methods=["POST"])
def add_inventory():

    item_name = request.form["item_name"]
    quantity = request.form["quantity"]
    unit = request.form["unit"]
    minimum_stock = request.form["minimum_stock"]

    cur = get_cursor()

    cur.execute("""
        INSERT INTO inventory
        (
            item_name,
            quantity,
            unit,
            minimum_stock
        )
        VALUES
        (%s,%s,%s,%s)
    """, (
        item_name,
        quantity,
        unit,
        minimum_stock
    ))

    mysql.connection.commit()

    close_cursor(cur)

    flash("Inventory Item Added Successfully!")

    return redirect("/inventory")
# ============================
# DELETE INVENTORY
# ============================

@app.route("/delete_inventory/<int:id>")
def delete_inventory(id):

    cur = get_cursor()

    cur.execute(
        "DELETE FROM inventory WHERE id=%s",
        (id,)
    )

    mysql.connection.commit()

    close_cursor(cur)

    flash("Inventory Deleted Successfully!")

    return redirect("/inventory")
# ============================
# EDIT INVENTORY
# ============================

@app.route("/edit_inventory/<int:id>", methods=["GET", "POST"])
def edit_inventory(id):

    cur = get_cursor()

    if request.method == "POST":

        item_name = request.form["item_name"]
        quantity = request.form["quantity"]
        unit = request.form["unit"]
        minimum_stock = request.form["minimum_stock"]

        cur.execute("""
            UPDATE inventory
            SET
                item_name=%s,
                quantity=%s,
                unit=%s,
                minimum_stock=%s
            WHERE id=%s
        """, (
            item_name,
            quantity,
            unit,
            minimum_stock,
            id
        ))

        mysql.connection.commit()

        close_cursor(cur)

        flash("Inventory Updated Successfully!")

        return redirect("/inventory")

    cur.execute(
        "SELECT * FROM inventory WHERE id=%s",
        (id,)
    )

    item = cur.fetchone()

    close_cursor(cur)

    return render_template(
        "edit_inventory.html",
        item=item
    )
# ============================
# REPORTS
# ============================

@app.route("/reports")
def reports():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    # Dashboard Cards
    cur.execute("SELECT IFNULL(SUM(order_total),0) AS total_revenue FROM customer_orders")
    total_revenue = cur.fetchone()["total_revenue"]

    cur.execute("""
        SELECT IFNULL(SUM(order_total),0) AS today_revenue
        FROM customer_orders
        WHERE DATE(created_at)=CURDATE()
    """)
    today_revenue = cur.fetchone()["today_revenue"]

    cur.execute("SELECT COUNT(*) AS total_orders FROM customer_orders")
    total_orders = cur.fetchone()["total_orders"]

    cur.execute("""
        SELECT IFNULL(AVG(order_total),0) AS average_order
        FROM customer_orders
    """)
    average_order = round(cur.fetchone()["average_order"],2)

    # Best Food
    cur.execute("""
        SELECT food_name,
               SUM(quantity) total_sold
        FROM order_items
        GROUP BY food_name
        ORDER BY total_sold DESC
        LIMIT 1
    """)

    best_food = cur.fetchone()

    # Top 5 Foods
    cur.execute("""
        SELECT food_name,
               SUM(quantity) total_sold
        FROM order_items
        GROUP BY food_name
        ORDER BY total_sold DESC
        LIMIT 5
    """)

    top_foods = cur.fetchall()

    close_cursor(cur)

    return render_template(
        "reports.html",
        total_revenue=total_revenue,
        today_revenue=today_revenue,
        total_orders=total_orders,
        average_order=average_order,
        best_food=best_food,
        top_foods=top_foods
    )

@app.route("/customers")
def customers():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    cur.execute("""
        SELECT
            customer_name,
            mobile,
            COUNT(*) AS total_orders,
            SUM(order_total) AS total_spent,
            MAX(created_at) AS last_visit
        FROM customer_orders
        GROUP BY customer_name, mobile
        ORDER BY total_spent DESC
    """)

    customers = cur.fetchall()

    close_cursor(cur)

    return render_template(
        "customers.html",
        customers=customers
    )
@app.route("/tables")
def tables():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    cur.execute("""
        SELECT *
        FROM restaurant_tables
        ORDER BY table_number
    """)

    tables = cur.fetchall()

    close_cursor(cur)

    return render_template(
        "tables.html",
        tables=tables
    )


@app.route("/update_table_status/<int:id>/<status>")
def update_table_status(id, status):

    cur = get_cursor()

    cur.execute("""
        UPDATE restaurant_tables
        SET status=%s
        WHERE id=%s
    """, (status, id))

    mysql.connection.commit()

    close_cursor(cur)

    flash("Table status updated successfully!")

    return redirect("/tables")
# ============================
# SETTINGS
# ============================

@app.route("/settings")
def settings():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    cur.execute("SELECT * FROM restaurant_settings LIMIT 1")

    settings = cur.fetchone()

    close_cursor(cur)

    return render_template(
        "settings.html",
        settings=settings
    )


@app.route("/update_settings", methods=["POST"])
def update_settings():

    restaurant_name = request.form["restaurant_name"]
    owner_name = request.form["owner_name"]
    phone = request.form["phone"]
    email = request.form["email"]
    address = request.form["address"]
    gst = request.form["gst"]
    currency = request.form["currency"]

    # Logo Upload
    logo = request.files["logo"]

    filename = ""

    if logo and logo.filename != "":

        filename = logo.filename

        logo.save(os.path.join("static/images", filename))

    cur = get_cursor()

    if filename != "":

        cur.execute("""
            UPDATE restaurant_settings
            SET
                restaurant_name=%s,
                owner_name=%s,
                phone=%s,
                email=%s,
                address=%s,
                gst=%s,
                currency=%s,
                logo=%s
            WHERE id=1
        """, (
            restaurant_name,
            owner_name,
            phone,
            email,
            address,
            gst,
            currency,
            filename
        ))

    else:

        cur.execute("""
            UPDATE restaurant_settings
            SET
                restaurant_name=%s,
                owner_name=%s,
                phone=%s,
                email=%s,
                address=%s,
                gst=%s,
                currency=%s
            WHERE id=1
        """, (
            restaurant_name,
            owner_name,
            phone,
            email,
            address,
            gst,
            currency
        ))

    mysql.connection.commit()

    close_cursor(cur)

    flash("Settings Updated Successfully!")

    return redirect("/settings")

@app.route("/generate_qr")
def generate_qr():

    import os

    qr_folder = "static/qr"

    if not os.path.exists(qr_folder):
        os.makedirs(qr_folder)

    for i in range(1, 11):

        img = qrcode.make(
            f"http://127.0.0.1:5000/?table={i}"
        )

        img.save(f"{qr_folder}/table_{i}.png")

    flash("QR Codes Generated Successfully!")

    return redirect("/tables")

# ============================
# PAYMENT DASHBOARD
# ============================

@app.route("/payments")
def payments():

    if "username" not in session:
        return redirect("/login")

    cur = get_cursor()

    # Cash
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            IFNULL(SUM(order_total),0) AS amount
        FROM customer_orders
        WHERE payment_method='Cash'
    """)
    cash = cur.fetchone()

    # UPI
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            IFNULL(SUM(order_total),0) AS amount
        FROM customer_orders
        WHERE payment_method='UPI'
    """)
    upi = cur.fetchone()

    # Card
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            IFNULL(SUM(order_total),0) AS amount
        FROM customer_orders
        WHERE payment_method='Card'
    """)
    card = cur.fetchone()

    # Pending
    cur.execute("""
        SELECT
            COUNT(*) AS total,
            IFNULL(SUM(order_total),0) AS amount
        FROM customer_orders
        WHERE payment_status='Pending'
    """)
    pending = cur.fetchone()

    # Total Revenue
    cur.execute("""
        SELECT
            IFNULL(SUM(order_total),0) AS revenue
        FROM customer_orders
    """)
    revenue = cur.fetchone()["revenue"]

    close_cursor(cur)

    return render_template(
        "payments.html",
        cash=cash,
        upi=upi,
        card=card,
        pending=pending,
        revenue=revenue
    )
# ============================
# TRACK ORDER
# ============================

@app.route("/track", methods=["GET", "POST"])
def track():

    orders = []

    if request.method == "POST":

        mobile = request.form["mobile"]

        cur = get_cursor()

        cur.execute("""
            SELECT *
            FROM customer_orders
            WHERE mobile=%s
            ORDER BY created_at DESC
        """, (mobile,))

        orders = cur.fetchall()

        close_cursor(cur)

    return render_template(
        "track.html",
        orders=orders
    )

@app.context_processor
def inject_settings():

    cur = get_cursor()

    cur.execute("SELECT * FROM restaurant_settings LIMIT 1")

    settings = cur.fetchone()

    close_cursor(cur)

    return dict(settings=settings)

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        print("Username:", username)
        print("Password:", password)

        cur = get_cursor()

        cur.execute("""
            SELECT *
            FROM users
            WHERE username=%s
            AND password=%s
        """, (username, password))

        user = cur.fetchone()

        print("Database Result:", user)

        close_cursor(cur)

        if user:

            session["username"] = user["username"]
            session["role"] = user["role"]

            print("Role:", user["role"])

            if user["role"] == "Admin":
                return redirect("/admin")

            elif user["role"] == "Kitchen":
                return redirect("/kitchen")

            elif user["role"] == "Cashier":
                return redirect("/orders")

        flash("Invalid Username or Password")

    return render_template("login.html")

@app.route("/logout")
def logout():

    session.clear()

    flash("Logged Out Successfully!")

    return redirect("/login")
@app.route("/reservation", methods=["GET", "POST"])
def reservation():

    if request.method == "POST":

        name = request.form["customer_name"]
        mobile = request.form["mobile"]
        table = request.form["table_number"]
        date = request.form["reservation_date"]
        time = request.form["reservation_time"]
        guests = request.form["guests"]

        cur = get_cursor()

        cur.execute("""
            INSERT INTO table_reservations
            (
                customer_name,
                mobile,
                table_number,
                reservation_date,
                reservation_time,
                guests
            )
            VALUES (%s,%s,%s,%s,%s,%s)
        """, (
            name,
            mobile,
            table,
            date,
            time,
            guests
        ))

        mysql.connection.commit()

        close_cursor(cur)

        flash("Table Reserved Successfully!")

        return redirect("/reservation")

    return render_template("reservation.html")
if __name__ == "__main__":
    app.run(debug=True)