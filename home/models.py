from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Category(models.Model):
    name = models.CharField(max_length=100)
    image = models.ImageField(
        upload_to='categories/',
        blank=True,
        null=True
    )

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=100)

    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE
    )

    price = models.FloatField()
    stock = models.IntegerField()
    image = models.ImageField(upload_to='products/')

    expiry_date = models.DateField(
        null=True,
        blank=True
    )

    restock_message = models.CharField(
        max_length=200,
        blank=True,
        null=True
    )
    brand = models.CharField(
    max_length=100,
    blank=True,
    default=""
)

    def __str__(self):
        return self.name

    @property
    def days_left(self):
        if not self.expiry_date:
            return None

        return (self.expiry_date - timezone.localdate()).days

    @property
    def is_expired(self):
        return (
            self.expiry_date is not None
            and self.days_left < 0
        )

    @property
    def discount_percentage(self):
        if self.days_left is None or self.days_left < 0:
            return 0
        elif self.days_left <= 3:
            return 30
        elif self.days_left <= 7:
            return 20
        elif self.days_left <= 15:
            return 10

        return 0

    @property
    def discounted_price(self):
        discount = self.discount_percentage

        return round(
            self.price - (self.price * discount / 100), 2
        )


class CartItem(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )
    quantity = models.IntegerField(default=1)

    def __str__(self):
        return self.product.name


class Order(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE
    )
    name = models.CharField(max_length=100)
    phone = models.CharField(max_length=15)
    email = models.EmailField()
    address = models.TextField()
    total_amount = models.FloatField()
    payment_method = models.CharField(max_length=20)
    payment_status = models.CharField(
        max_length=30,
        default="Pending"
    )
    order_date = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order {self.id}"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT
    )

    quantity = models.IntegerField(default=1)
    price = models.FloatField()

    def __str__(self):
        return self.product.name

class Wishlist(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='wishlist_items'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='wishlisted_by'
    )

    added_date = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"


class PriceDropNotification(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='price_notifications'
    )

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE
    )

    old_price = models.FloatField()
    new_price = models.FloatField()

    message = models.CharField(max_length=255)

    is_read = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.product.name}"

class Invoice(models.Model):
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='invoice'
    )
    invoice_number = models.CharField(max_length=50, unique=True)
    pdf_file = models.FileField(
        upload_to='invoices/',
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.invoice_number


class RewardProfile(models.Model):
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='reward_profile'
    )
    points = models.IntegerField(default=0)

    def __str__(self):
        return self.user.username


class RewardTransaction(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reward_transactions'
    )
    points = models.IntegerField()
    transaction_type = models.CharField(max_length=20)
    description = models.CharField(max_length=200)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} - {self.points}"


class GiftCard(models.Model):
    code = models.CharField(max_length=30, unique=True)
    purchased_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='purchased_gift_cards'
    )
    recipient_email = models.EmailField()
    amount = models.FloatField()
    balance = models.FloatField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code


class DeliveryProof(models.Model):
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='delivery_proof'
    )
    image = models.ImageField(upload_to='delivery_proofs/')
    note = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    customer_confirmed = models.BooleanField(default=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"Delivery Proof - Order {self.order.id}"


class ProductReview(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='product_reviews'
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='reviews'
    )
    rating = models.IntegerField(
        validators=[
        MinValueValidator(1),
        MaxValueValidator(5)
    ]
    )
    review = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'product')

    def __str__(self):
        return f"{self.product.name} - {self.rating} Stars"
