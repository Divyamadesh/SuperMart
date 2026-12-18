
from django.contrib import admin
from .models import (
    Category,
    Product,
    CartItem,
    Order,
    OrderItem,
    GiftCard,
    DeliveryProof
)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'name',
        'category',
        'price',
        'stock',
        'expiry_date',
        'restock_message',
    )

    list_filter = ('category', 'expiry_date')
    search_fields = ('name',)


@admin.register(GiftCard)
class GiftCardAdmin(admin.ModelAdmin):

    list_display = (
        'code',
        'purchased_by',
        'recipient_email',
        'amount',
        'balance',
        'is_active',
        'created_at',
    )

    list_filter = ('is_active', 'created_at')

    search_fields = (
        'code',
        'recipient_email'
    )

    readonly_fields = ('created_at',)


@admin.register(DeliveryProof)
class DeliveryProofAdmin(admin.ModelAdmin):

    list_display = (
        'order',
        'note',
        'uploaded_at',
        'customer_confirmed',
        'confirmed_at',
    )

    list_filter = (
        'customer_confirmed',
        'uploaded_at',
    )

    search_fields = (
        'order__id',
        'order__name',
        'note',
    )

    readonly_fields = (
        'uploaded_at',
        'confirmed_at',
    )


admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)
