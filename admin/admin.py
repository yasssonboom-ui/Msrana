import hmac
import os
import re
from datetime import datetime
from functools import wraps
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import selectinload

from mainpage.mainpage import verify_csrf_token
from modules.modules import Categories, ProductPhotos, Products, Session, orders

admin = Blueprint("admin", __name__)

ORDER_STATUSES = ("Received", "Preparing", "Shipped", "Complete")
MAX_PRODUCT_PHOTOS = 8
MAX_PHOTO_BYTES = 5 * 1024 * 1024
ALLOWED_PHOTO_EXTENSIONS = {".jpg": ".jpg", ".jpeg": ".jpg", ".png": ".png", ".webp": ".webp"}
ORDER_STATUS_LABELS = {
    "Received": "وصل جديد",
    "Preparing": "بنحضّره",
    "Shipped": "اتشحن",
    "Complete": "اتسلّم",
}
ARABIC_WEEKDAYS = (
    "الاتنين",
    "التلات",
    "الأربع",
    "الخميس",
    "الجمعة",
    "السبت",
    "الأحد",
)
ARABIC_MONTHS = (
    "يناير",
    "فبراير",
    "مارس",
    "أبريل",
    "مايو",
    "يونيو",
    "يوليو",
    "أغسطس",
    "سبتمبر",
    "أكتوبر",
    "نوفمبر",
    "ديسمبر",
)


def format_arabic_date(value: datetime) -> str:
    return f"{ARABIC_WEEKDAYS[value.weekday()]}، {value.day} {ARABIC_MONTHS[value.month - 1]} {value.year}"


def read_product_photos() -> list[tuple[str, bytes]]:
    uploads = [photo for photo in request.files.getlist("photos") if photo.filename]
    if len(uploads) > MAX_PRODUCT_PHOTOS:
        abort(400, description=f"اختاري لحد {MAX_PRODUCT_PHOTOS} صور للعطر.")

    photos = []
    for upload in uploads:
        extension = Path(upload.filename or "").suffix.lower()
        stored_extension = ALLOWED_PHOTO_EXTENSIONS.get(extension)
        if stored_extension is None:
            abort(400, description="ارفعي صور بصيغة JPG أو PNG أو WEBP بس.")

        content = upload.stream.read(MAX_PHOTO_BYTES + 1)
        if len(content) > MAX_PHOTO_BYTES:
            abort(400, description="حجم الصورة الواحدة لازم يكون أقل من ٥ ميجابايت.")

        is_jpeg = stored_extension == ".jpg" and content.startswith(b"\xff\xd8\xff")
        is_png = stored_extension == ".png" and content.startswith(b"\x89PNG\r\n\x1a\n")
        is_webp = (
            stored_extension == ".webp"
            and content.startswith(b"RIFF")
            and content[8:12] == b"WEBP"
        )
        if not (is_jpeg or is_png or is_webp):
            abort(400, description="محتوى الصورة مش مطابق لصيغتها.")

        photos.append((f"{uuid4().hex}{stored_extension}", content))
    return photos


def read_product_options() -> dict[str, list[str]]:
    names = request.form.getlist("option_name")
    raw_values = request.form.getlist("option_values")
    if len(names) != len(raw_values) or len(names) > 8:
        abort(400, description="راجعي تفاصيل المنتج اللي ضفتيها.")

    options: dict[str, list[str]] = {}
    for raw_name, raw_option_values in zip(names, raw_values):
        name = raw_name.strip()
        values_text = raw_option_values.strip()
        if not name and not values_text:
            continue
        if not name or not values_text or len(name) > 40:
            abort(400, description="اكتبي اسم التفصيلة وكل اختياراتها.")
        values = [value.strip() for value in re.split(r"[,،;؛]", values_text)]
        if (
            not values
            or len(values) > 20
            or any(not value or len(value) > 80 for value in values)
            or len({value.casefold() for value in values}) != len(values)
            or name in options
        ):
            abort(400, description="راجعي اختيارات كل تفصيلة؛ افصلي بينهم بفاصلة.")
        options[name] = values
    return options


def signed_in(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("store_signed_in"):
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)

    return wrapped


@admin.route("/login", methods=["GET", "POST"])
def login():
    if session.get("store_signed_in"):
        return redirect(url_for("admin.dashboard"))
    if request.method == "POST":
        verify_csrf_token()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        expected_email = os.environ.get("MSRANA_ADMIN_EMAIL", "msranastore@gmail.com").strip().lower()
        expected_password = os.environ.get("MSRANA_ADMIN_PASSWORD", "12345678")
        if hmac.compare_digest(email.encode("utf-8"), expected_email.encode("utf-8")) and hmac.compare_digest(
            password.encode("utf-8"), expected_password.encode("utf-8")
        ):
            session.clear()
            session["store_signed_in"] = True
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("mainpage.home"))
    return render_template("admin/login.html")


@admin.get("/dashboard")
@signed_in
def dashboard():
    with Session() as db:
        products = (
            db.query(Products)
            .options(selectinload(Products.category), selectinload(Products.photos))
            .order_by(Products.id.desc())
            .all()
        )
        categories = db.query(Categories).order_by(Categories.name).all()
        received_orders = (
            db.query(orders)
            .options(selectinload(orders.product))
            .order_by(orders.created_at.desc(), orders.id.desc())
            .all()
        )
        order_count = len(received_orders)
        pending_count = sum(order.status in ("Received", "Preparing") for order in received_orders)
        revenue = sum(
            order.product.sale_price * order.quantity
            for order in received_orders
            if order.status == "Complete"
        )
    return render_template(
        "admin/dashboard.html",
        products=products,
        categories=categories,
        orders=received_orders,
        order_count=order_count,
        pending_count=pending_count,
        revenue=revenue,
        order_statuses=ORDER_STATUSES,
        order_status_labels=ORDER_STATUS_LABELS,
        format_arabic_date=format_arabic_date,
        today=format_arabic_date(datetime.now()),
    )


@admin.post("/products")
@signed_in
def add_product():
    verify_csrf_token()
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    category_id = request.form.get("category_id", type=int)
    sale_price = request.form.get("sale_price", type=int)
    original_price = request.form.get("original_price", type=int)
    photos = read_product_photos()
    options = read_product_options()

    if (
        not name
        or len(name) > 120
        or len(description) > 2000
        or sale_price is None
        or original_price is None
        or sale_price <= 0
        or original_price <= sale_price
        or original_price > 100000
    ):
        abort(400, description="اكتبي اسم العطر وسعره بعد الخصم وقبل الخصم بشكل صحيح.")
    if category_id is None:
        abort(400, description="اختاري مجموعة للعطر.")

    upload_directory = Path(current_app.root_path) / "static" / "uploads" / "products"
    saved_files: list[Path] = []
    try:
        with Session() as db:
            category = db.get(Categories, category_id)
            if category is None:
                abort(400, description="المجموعة دي مش متاحة.")
            upload_directory.mkdir(parents=True, exist_ok=True)
            for filename, content in photos:
                photo_path = upload_directory / filename
                photo_path.write_bytes(content)
                saved_files.append(photo_path)

            product = Products(
                name=name,
                description=description,
                sale_price=sale_price,
                original_price=original_price,
                options=options,
                category=category,
            )
            product.photos = [
                ProductPhotos(filename=filename, position=position)
                for position, (filename, _) in enumerate(photos)
            ]
            db.add(product)
            db.commit()
    except (OSError, SQLAlchemyError):
        for saved_file in saved_files:
            if saved_file.exists():
                saved_file.unlink()
        raise

    flash("عطرك الجديد بقى في المجموعة.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.post("/categories")
@signed_in
def add_category():
    verify_csrf_token()
    name = request.form.get("name", "").strip()
    if not name or len(name) > 80:
        abort(400, description="اكتبي اسم القسم في حدود ٨٠ حرف.")
    with Session() as db:
        if db.query(Categories).filter_by(name=name).first():
            flash("القسم ده موجود قبل كده.", "error")
        else:
            db.add(Categories(name=name))
            db.commit()
            flash("القسم الجديد اتضاف.", "success")
    return redirect(url_for("admin.dashboard") + "#categories")


@admin.post("/categories/<int:category_id>/delete")
@signed_in
def delete_category(category_id: int):
    verify_csrf_token()
    with Session() as db:
        category = db.get(Categories, category_id)
        if category is None:
            abort(404)
        if db.query(Products).filter_by(category_id=category_id).first():
            flash("ما ينفعش تمسحي قسم فيه منتجات؛ انقلي المنتجات لقسم تاني الأول.", "error")
        else:
            db.delete(category)
            db.commit()
            flash("القسم اتمسح.", "success")
    return redirect(url_for("admin.dashboard") + "#categories")


@admin.post("/products/<int:product_id>/delete")
@signed_in
def delete_product(product_id: int):
    verify_csrf_token()
    with Session() as db:
        product = db.get(Products, product_id)
        if product is None:
            abort(404)
        if db.query(orders).filter_by(product_id=product_id).first():
            flash("ما ينفعش تمسحي عطر عليه طلبات سابقة.", "error")
        else:
            photo_files = [
                Path(current_app.root_path) / "static" / "uploads" / "products" / photo.filename
                for photo in product.photos
            ]
            db.delete(product)
            db.commit()
            for photo_file in photo_files:
                if photo_file.exists():
                    photo_file.unlink()
            flash("العطر اتمسح من المجموعة.", "success")
    return redirect(url_for("admin.dashboard"))


@admin.post("/orders/<int:order_id>/status")
@signed_in
def update_order(order_id: int):
    verify_csrf_token()
    status = request.form.get("status", "")
    if status not in ORDER_STATUSES:
        abort(400, description="حالة الطلب دي مش متاحة.")
    with Session() as db:
        order = db.get(orders, order_id)
        if order is None:
            abort(404)
        order.status = status
        db.commit()
    flash("حالة الطلب اتحدّثت.", "success")
    return redirect(url_for("admin.dashboard") + "#orders")


@admin.post("/logout")
@signed_in
def logout():
    verify_csrf_token()
    session.clear()
    return redirect(url_for("mainpage.home"))
