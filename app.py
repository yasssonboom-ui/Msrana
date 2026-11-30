from flask import Flask, render_template
from sqlalchemy import inspect as sqlalchemy_inspect, text
from werkzeug.exceptions import HTTPException
import os

app = Flask(__name__)
app.secret_key = os.environ.get("MSRANA_SECRET_KEY") or os.urandom(32)
app.config["MAX_CONTENT_LENGTH"] = 45 * 1024 * 1024


def arabic_digits(value: object) -> str:
    return str(value).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


app.jinja_env.filters["ar_digits"] = arabic_digits


@app.errorhandler(HTTPException)
def handle_http_error(error: HTTPException):
    status_code = error.code or 500
    if status_code == 400:
        description = error.description
    elif status_code == 413:
        description = "الملف كبير زيادة عن اللزوم."
    else:
        description = "مش لاقيين الصفحة اللي بتدوري عليها."
    return render_template(
        "error.html",
        error_description=description,
        status_code=status_code,
    ), status_code


@app.errorhandler(500)
def handle_server_error(_error):
    status_code = _error.code or 500
    return render_template(
        "error.html",
        error_description="حصلت مشكلة عندنا، جربي تاني كمان شوية.",
        status_code=status_code,
    ), status_code


from admin.admin import admin
from mainpage.mainpage import mainpage
from modules.modules import Categories, Products, Session, base, engine


app.register_blueprint(mainpage)
app.register_blueprint(admin)


def initialize_store() -> None:
    base.metadata.create_all(engine)
    product_columns = {column["name"] for column in sqlalchemy_inspect(engine).get_columns("products")}
    if "original_price" not in product_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE products ADD COLUMN original_price INTEGER"))
    if "options" not in product_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE products ADD COLUMN options JSON NOT NULL DEFAULT '{}'"))
    order_columns = {column["name"] for column in sqlalchemy_inspect(engine).get_columns("orders")}
    if "product_options" not in order_columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE orders ADD COLUMN product_options JSON NOT NULL DEFAULT '{}'"))

    with Session() as db:
        category_names = {
            "Signature": "توقيع رنا",
            "For her": "للنساء",
            "For him": "للرجال",
        }
        categories = db.query(Categories).all()
        categories_changed = False
        for category in categories:
            localized_name = category_names.get(category.name)
            if localized_name is not None:
                category.name = localized_name
                categories_changed = True
        if categories_changed:
            db.commit()

        if not categories:
            db.add_all(
                [
                    Categories(name="توقيع رنا"),
                    Categories(name="للنساء"),
                    Categories(name="للرجال"),
                ]
            )
            db.commit()

        if db.query(Products).count() == 0:
            categories = {category.name: category for category in db.query(Categories).all()}
            if all(name in categories for name in ("توقيع رنا", "للرجال", "للنساء")):
                db.add_all(
                    [
                        Products(
                            name="وردة رقم ٨",
                            description="ريحة ورد هادية مع لمسة عنبر دافية وساحرة.",
                            sale_price=690,
                            original_price=890,
                            category=categories["توقيع رنا"],
                        ),
                        Products(
                            name="عود مخملي",
                            description="ريحة عود غنية وعصرية بلمسة فانيليا كريمي.",
                            sale_price=820,
                            original_price=990,
                            category=categories["للرجال"],
                        ),
                        Products(
                            name="همسة ياسمين",
                            description="ياسمين فريش ومسك أبيض يناسبوا كل يوم.",
                            sale_price=640,
                            original_price=790,
                            category=categories["للنساء"],
                        ),
                    ]
                )
                db.commit()

        product_translations = {
            "Rose No. 8": (
                "وردة رقم ٨",
                "ريحة ورد هادية مع لمسة عنبر دافية وساحرة.",
            ),
            "Velvet Oud": (
                "عود مخملي",
                "ريحة عود غنية وعصرية بلمسة فانيليا كريمي.",
            ),
            "Petal Muse": (
                "همسة ياسمين",
                "ياسمين فريش ومسك أبيض يناسبوا كل يوم.",
            ),
        }
        products_changed = False
        for product in db.query(Products).all():
            translation = product_translations.get(product.name)
            if translation is not None:
                product.name, product.description = translation
                products_changed = True
        if products_changed:
            db.commit()


initialize_store()