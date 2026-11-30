from flask import Blueprint
from sqlalchemy import JSON, Column, DateTime, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

modules = Blueprint("modules", __name__)

engine = create_engine("sqlite:///Main.db", connect_args={"check_same_thread": False})
session = sessionmaker(bind=engine, expire_on_commit=False)
Session = session
base = declarative_base()


class Categories(base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True)
    name = Column(String(80), unique=True, nullable=False)
    products = relationship("Products", back_populates="category")


class Products(base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False, default="")
    sale_price = Column("price", Integer, nullable=False)
    original_price = Column(Integer)
    options = Column(JSON, nullable=False, default=dict)
    category_id = Column(Integer, ForeignKey("categories.id"), nullable=False)
    category = relationship("Categories", back_populates="products")
    orders = relationship("orders", back_populates="product")
    photos = relationship(
        "ProductPhotos",
        back_populates="product",
        cascade="all, delete-orphan",
        order_by="ProductPhotos.position",
    )


class ProductPhotos(base):
    __tablename__ = "product_photos"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    filename = Column(String(100), nullable=False)
    position = Column(Integer, nullable=False, default=0)
    product = relationship("Products", back_populates="photos")


class orders(base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    customer_name = Column(String(120), nullable=False, default="")
    customer_email = Column(String(254), nullable=False, default="")
    customer_phone = Column(String(40), nullable=False, default="")
    delivery_address = Column(Text, nullable=False, default="")
    status = Column(String(30), nullable=False, default="Received")
    product_options = Column(JSON, nullable=False, default=dict)
    created_at = Column(DateTime, nullable=False)
    product = relationship("Products", back_populates="orders")
