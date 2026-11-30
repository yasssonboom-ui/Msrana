import hmac
import re
import secrets
from datetime import datetime

from flask import Blueprint, abort, jsonify, render_template, request, session
from sqlalchemy.orm import selectinload

from modules.modules import Categories, Products, Session, orders

mainpage = Blueprint("mainpage", __name__)


@mainpage.app_context_processor
def inject_csrf_token():
    def csrf_token() -> str:
        token = session.get("_csrf_token")
        if token is None:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    return {"csrf_token": csrf_token}


def verify_csrf_token() -> None:
    submitted = request.form.get("_csrf_token") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf_token", "")
    if not expected or not hmac.compare_digest(submitted, expected):
        abort(400, description="الجلسة انتهت، حدّثي الصفحة وجربي تاني.")


@mainpage.get("/")
def home():
    with Session() as db:
        products = (
            db.query(Products)
            .options(selectinload(Products.category), selectinload(Products.photos))
            .order_by(Products.id)
            .all()
        )
        categories = db.query(Categories).order_by(Categories.id).all()
        product_data = [
            {
                "id": product.id,
                "name": product.name,
                "price": product.sale_price,
                "options": product.options or {},
            }
            for product in products
        ]
    return render_template(
        "mainpage/index.html",
        products=products,
        categories=categories,
        product_data=product_data,
    )


@mainpage.get("/products/<int:product_id>")
def product_detail(product_id: int):
    with Session() as db:
        product = (
            db.query(Products)
            .options(selectinload(Products.category), selectinload(Products.photos))
            .filter_by(id=product_id)
            .first()
        )
        if product is None:
            abort(404)
        product_data = [
            {
                "id": item.id,
                "name": item.name,
                "price": item.sale_price,
                "options": item.options or {},
            }
            for item in db.query(Products).order_by(Products.id).all()
        ]
    return render_template("mainpage/product.html", product=product, product_data=product_data)


@mainpage.post("/checkout")
def checkout():
    verify_csrf_token()
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="حدّثي الصفحة وجربي تاني."), 400

    customer = payload.get("customer")
    items = payload.get("items")
    if not isinstance(customer, dict) or not isinstance(items, list) or not items:
        return jsonify(error="الشنطة فاضية أو بياناتك مش كاملة."), 400

    name = str(customer.get("name", "")).strip()
    email = str(customer.get("email", "")).strip()
    phone = str(customer.get("phone", "")).strip()
    address = str(customer.get("address", "")).strip()
    if (
        not name
        or len(name) > 120
        or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email)
        or len(email) > 254
        or not phone
        or len(phone) > 40
        or not address
        or len(address) > 1000
    ):
        return jsonify(error="اكتبي بيانات تواصل وعنوان توصيل مظبوطين."), 400

    normalized_items: list[tuple[int, int, dict[str, str]]] = []
    for item in items:
        if not isinstance(item, dict):
            return jsonify(error="في منتج في الشنطة بياناته مش مظبوطة."), 400
        try:
            product_id = int(item.get("id"))
            quantity = int(item.get("quantity"))
        except (TypeError, ValueError):
            return jsonify(error="في منتج في الشنطة بياناته مش مظبوطة."), 400
        if product_id < 1 or quantity < 1 or quantity > 50:
            return jsonify(error="راجعي الكمية المطلوبة من كل منتج."), 400
        options = item.get("options", {})
        if not isinstance(options, dict) or any(
            not isinstance(key, str) or not isinstance(value, str) for key, value in options.items()
        ):
            return jsonify(error="اختيارات المنتج مش مظبوطة."), 400
        normalized_items.append((product_id, quantity, options))

    with Session() as db:
        products = {
            product.id: product
            for product in db.query(Products).filter(
                Products.id.in_([item[0] for item in normalized_items])
            ).all()
        }
        if len(products) != len({product_id for product_id, _, _ in normalized_items}):
            return jsonify(error="في منتج في الشنطة مبقاش متاح."), 400

        for product_id, quantity, selected_options in normalized_items:
            allowed_options = products[product_id].options or {}
            if (
                not isinstance(allowed_options, dict)
                or set(selected_options) != set(allowed_options)
                or any(
                    not isinstance(values, list) or selected_options[name] not in values
                    for name, values in allowed_options.items()
                )
            ):
                return jsonify(error="اختاري كل تفاصيل المنتج من الشنطة قبل تأكيد الطلب."), 400
            db.add(
                orders(
                    product_id=product_id,
                    quantity=quantity,
                    product_options=selected_options,
                    customer_name=name,
                    customer_email=email,
                    customer_phone=phone,
                    delivery_address=address,
                    status="Received",
                    created_at=datetime.now(),
                )
            )
        db.commit()

    return jsonify(message="طلبك وصلنا، هنكلمك قريب.")
