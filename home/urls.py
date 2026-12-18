from django.urls import path
from . import views

urlpatterns = [
    path('', views.login, name='login'),
    path('signup/', views.signup, name='signup'),
    path('homepage/', views.homepage, name='home'),
    path('products/', views.products, name='products'),
    path('contact/', views.contact, name='contact'),

    path('add-to-cart/<int:product_id>/', views.add_to_cart, name='add_to_cart'),
    path('cart/', views.cart, name='cart'),
    path('remove-cart/<int:item_id>/', views.remove_from_cart, name='remove_from_cart'),
    path('decrease-cart/<int:item_id>/', views.decrease_quantity, name='decrease_quantity'),
    path('increase-cart/<int:item_id>/', views.increase_quantity, name='increase_quantity'),

    path('checkout/', views.checkout, name='checkout'),
    path('order-success/<int:order_id>/', views.order_success, name='order_success'),

    path('download-invoice/<int:order_id>/', views.download_invoice, name='download_invoice'),

    path('wishlist/', views.wishlist, name='wishlist'),
    path('add-to-wishlist/<int:product_id>/', views.add_to_wishlist, name='add_to_wishlist'),
    path('remove-from-wishlist/<int:product_id>/', views.remove_from_wishlist, name='remove_from_wishlist'),

    path('notifications/', views.notifications, name='notifications'),
    path('mark-notification-read/<int:notification_id>/', views.mark_notification_read, name='mark_notification_read'),

    path('demo-payment/<int:order_id>/', views.demo_payment, name='demo_payment'),

    path('my-rewards/', views.my_rewards, name='my_rewards'),
    # path('login-history/', views.login_history, name='login_history'),
]
