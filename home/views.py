from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib import messages
from django.contrib.auth import authenticate, login as auth_login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.utils import timezone
from django.core.files.base import ContentFile
from django.db.models import Q
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet

from .models import (
    Product,
    Category,
    CartItem,
    Order,
    OrderItem,
    Wishlist,
    PriceDropNotification,
    Invoice,
    RewardProfile,
    RewardTransaction,
    GiftCard
)
from xml.sax.saxutils import escape

# REWARD POINTS HELPER

def award_order_points(order):

    if order.payment_status != "Paid" and order.payment_method != "COD":
        return

    description = f"Order #{order.id} reward points"

    already_awarded = RewardTransaction.objects.filter(
        user=order.user,
        transaction_type="Earned",
        description=description
    ).exists()

    if already_awarded:
        return

    earned_points = int(order.total_amount // 10)

    if earned_points <= 0:
        return

    profile, created = RewardProfile.objects.get_or_create(
        user=order.user
    )

    profile.points += earned_points
    profile.save()

    RewardTransaction.objects.create(
        user=order.user,
        points=earned_points,
        transaction_type="Earned",
        description=description
    )

def generate_invoice_pdf(order):

    invoice, created = Invoice.objects.get_or_create(
        order=order,
        defaults={
            'invoice_number': f'SM-{order.id:06d}'
        }
    )

    if invoice.pdf_file:
        return invoice

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=A4
    )

    styles = getSampleStyleSheet()
    elements = []

    elements.append(
        Paragraph("SUPERMART", styles['Title'])
    )

    elements.append(
        Paragraph("Digital Invoice", styles['Heading2'])
    )

    elements.append(Spacer(1, 20))

    elements.append(
        Paragraph(
            f"Invoice Number: {escape(invoice.invoice_number)}",
            styles['Normal']
        )
    )

    elements.append(
        Paragraph(
            f"Order ID: {order.id}",
            styles['Normal']
        )
    )

    elements.append(
        Paragraph(
            f"Date: {order.order_date.strftime('%d-%m-%Y')}",
            styles['Normal']
        )
    )

    elements.append(Spacer(1, 15))

    elements.append(
        Paragraph("Customer Details", styles['Heading2'])
    )

    elements.append(
        Paragraph(f"Name: {escape(order.name)}", styles['Normal'])
    )

    elements.append(
        Paragraph(f"Phone: {escape(order.phone)}", styles['Normal'])
    )

    elements.append(
        Paragraph(f"Email: {escape(order.email)}", styles['Normal'])
    )

    elements.append(
        Paragraph(f"Address: {escape(order.address)}", styles['Normal'])
    )

    elements.append(Spacer(1, 20))

    data = [
        ['Product', 'Quantity', 'Price', 'Subtotal']
    ]

    for item in order.items.all():

        data.append([
            escape(item.product.name),
            str(item.quantity),
            f"Rs. {item.price:.2f}",
            f"Rs. {item.price * item.quantity:.2f}"
        ])

    data.append([
        '',
        '',
        'Total',
        f"Rs. {order.total_amount:.2f}"
    ])

    table = Table(data, repeatRows=1)

    table.setStyle(
        TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('GRID', (0, 0), (-1, -1), 1, colors.grey),
            ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
            ('PADDING', (0, 0), (-1, -1), 8),
            ('BACKGROUND', (0, -1), (-1, -1), colors.lightgrey),
        ])
    )

    elements.append(table)
    elements.append(Spacer(1, 25))

    elements.append(
        Paragraph(
            "Thank you for shopping with SuperMart!",
            styles['Heading3']
        )
    )

    document.build(elements)

    pdf_data = buffer.getvalue()

    invoice.pdf_file.save(
        f'{invoice.invoice_number}.pdf',
        ContentFile(pdf_data),
        save=True
    )

    return invoice



# LOGIN

def login(request):

    if request.method == "POST":

        username = request.POST.get('username')
        password = request.POST.get('password')

        user = authenticate(
            request,
            username=username,
            password=password
        )

        if user is not None:

            auth_login(request, user)

            if not request.session.session_key:
                request.session.save()
            return redirect('home')

        messages.error(
            request,
            "Invalid username or password!"
        )

    return render(request, "login.html")


# SIGNUP

def signup(request):

    if request.method == "POST":

        username = request.POST.get('username')
        email = request.POST.get('email')
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')

        if password != confirm_password:

            messages.error(
                request,
                "Passwords do not match!"
            )

        elif User.objects.filter(username=username).exists():

            messages.error(
                request,
                "Username already exists!"
            )

        else:

            User.objects.create_user(
                username=username,
                email=email,
                password=password
            )

            messages.success(
                request,
                "Account created successfully!"
            )

            return redirect('login')

    return render(request, 'signup.html')


# HOMEPAGE

@login_required(login_url='login')
def homepage(request):

    categories = Category.objects.all()

    return render(request, 'homepage.html', {
        'categories': categories
    })


# PRODUCTS WITH ADVANCED FILTERS

@login_required(login_url='login')
def products(request):

    categories = Category.objects.all()

    product_list = Product.objects.select_related(
        'category'
    ).all()

    today = timezone.localdate()

    category_id = request.GET.get('category', '').strip()
    brand = request.GET.get('brand', '').strip()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    expiry = request.GET.get('expiry', '').strip()
    availability = request.GET.get('availability', '').strip()

    if category_id:

        if category_id.isdigit():

            product_list = product_list.filter(
                category_id=int(category_id)
            )

        else:

            messages.error(
                request,
                'Please select a valid category.'
            )

    if brand:

        product_list = product_list.filter(
            brand__iexact=brand
        )

    try:

        if min_price:

            product_list = product_list.filter(
                price__gte=float(min_price)
            )

        if max_price:

            product_list = product_list.filter(
                price__lte=float(max_price)
            )

        if min_price and max_price:

            if float(min_price) > float(max_price):

                messages.error(
                    request,
                    'Minimum price cannot be greater than maximum price.'
                )

                product_list = Product.objects.none()

    except (ValueError, TypeError):

        messages.error(
            request,
            'Please enter valid minimum and maximum prices.'
        )

        product_list = Product.objects.none()

    if expiry == 'expired':

        product_list = product_list.filter(
            expiry_date__lt=today
        )

    elif expiry == 'not_expired':

        product_list = product_list.filter(
            Q(expiry_date__gte=today) |
            Q(expiry_date__isnull=True)
        )

    if availability == 'in_stock':

        product_list = product_list.filter(
            stock__gt=0
        )

    elif availability == 'out_of_stock':

        product_list = product_list.filter(
            stock__lte=0
        )

    brands = Product.objects.exclude(
        brand__isnull=True
    ).exclude(
        brand__exact=''
    ).values_list(
        'brand',
        flat=True
    ).distinct().order_by('brand')

    wishlist_ids = Wishlist.objects.filter(
        user=request.user
    ).values_list(
        'product_id',
        flat=True
    )

    return render(request, 'products.html', {
        'products': product_list,
        'categories': categories,
        'brands': brands,
        'selected_category': category_id,
        'selected_brand': brand,
        'selected_expiry': expiry,
        'selected_availability': availability,
        'min_price': min_price,
        'max_price': max_price,
        'wishlist_ids': wishlist_ids
    })


# CONTACT

@login_required(login_url='login')
def contact(request):

    return render(request, "contact.html")


# ADD / REMOVE WISHLIST

@login_required(login_url='login')
@require_POST
def add_to_wishlist(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    wishlist_item = Wishlist.objects.filter(
        user=request.user,
        product=product
    )

    if wishlist_item.exists():

        wishlist_item.delete()

        messages.success(
            request,
            "Removed from Wishlist ❤️"
        )

    else:

        Wishlist.objects.create(
            user=request.user,
            product=product
        )

        messages.success(
            request,
            "Added to Wishlist ❤️"
        )

    return redirect(
        request.META.get('HTTP_REFERER', 'products')
    )


# REMOVE FROM WISHLIST

@login_required(login_url='login')
@require_POST
def remove_from_wishlist(request, product_id):

    wishlist_item = get_object_or_404(
        Wishlist,
        user=request.user,
        product_id=product_id
    )

    wishlist_item.delete()

    messages.success(
        request,
        "Product removed from wishlist!"
    )

    return redirect('wishlist')


# MY WISHLIST

@login_required(login_url='login')
def wishlist(request):

    wishlist_items = Wishlist.objects.filter(
        user=request.user
    ).select_related(
        'product',
        'product__category'
    ).order_by('-added_date')

    return render(request, 'wishlist.html', {
        'wishlist_items': wishlist_items
    })


# PRICE DROP NOTIFICATIONS

@login_required(login_url='login')
def notifications(request):

    notification_list = PriceDropNotification.objects.filter(
        user=request.user
    ).select_related(
        'product'
    ).order_by('-created_at')

    unread_count = notification_list.filter(
        is_read=False
    ).count()

    return render(request, 'notifications.html', {
        'notifications': notification_list,
        'unread_count': unread_count
    })


# MARK NOTIFICATION AS READ

@login_required(login_url='login')
@require_POST
def mark_notification_read(request, notification_id):

    notification = get_object_or_404(
        PriceDropNotification,
        id=notification_id,
        user=request.user
    )

    notification.is_read = True

    notification.save(
        update_fields=['is_read']
    )

    return redirect('notifications')


# MY REWARDS

@login_required(login_url='login')
def my_rewards(request):

    reward_profile, created = RewardProfile.objects.get_or_create(
        user=request.user
    )

    reward_history = RewardTransaction.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(request, 'my_rewards.html', {
        'reward_profile': reward_profile,
        'reward_history': reward_history
    })


# ADD TO CART

@login_required(login_url='login')
def add_to_cart(request, product_id):

    product = get_object_or_404(
        Product,
        id=product_id
    )

    if product.is_expired:

        messages.error(
            request,
            "This product has expired."
        )

        return redirect('products')

    if product.stock <= 0:

        messages.error(
            request,
            "This product is out of stock."
        )

        return redirect('products')

    item, created = CartItem.objects.get_or_create(
        product=product
    )

    if not created:

        if item.quantity >= product.stock:

            messages.error(
                request,
                "Not enough stock available!"
            )

            return redirect('cart')

        item.quantity += 1
        item.save()

    messages.success(
        request,
        "Product added to cart successfully!"
    )

    return redirect('cart')


# CART

@login_required(login_url='login')
def cart(request):

    cart_items = CartItem.objects.select_related(
        'product'
    ).all()

    for item in cart_items:

        item.subtotal = (
            item.product.discounted_price * item.quantity
        )

    total = sum(
        item.subtotal for item in cart_items
    )

    return render(request, "cart.html", {
        'cart_items': cart_items,
        'total': total
    })


# REMOVE FROM CART

@login_required(login_url='login')
@require_POST
def remove_from_cart(request, item_id):

    item = get_object_or_404(
        CartItem,
        id=item_id
    )

    item.delete()

    messages.success(
        request,
        "Product removed from cart!"
    )

    return redirect('cart')


# DECREASE QUANTITY

@login_required(login_url='login')
@require_POST
def decrease_quantity(request, item_id):

    item = get_object_or_404(
        CartItem,
        id=item_id
    )

    if item.quantity > 1:

        item.quantity -= 1
        item.save()

    else:

        item.delete()

    return redirect('cart')


# INCREASE QUANTITY

@login_required(login_url='login')
@require_POST
def increase_quantity(request, item_id):

    item = get_object_or_404(
        CartItem,
        id=item_id
    )

    if item.quantity < item.product.stock:

        item.quantity += 1
        item.save()

    else:

        messages.error(
            request,
            "Not enough stock available!"
        )

    return redirect('cart')


# CHECKOUT WITH REWARD POINTS AND GIFT CARD

@login_required(login_url='login')
def checkout(request):

    cart_items = CartItem.objects.select_related(
        'product'
    ).all()

    if not cart_items.exists():

        messages.error(
            request,
            "Your cart is empty!"
        )

        return redirect('cart')

    for item in cart_items:

        item.subtotal = (
            item.product.discounted_price * item.quantity
        )

    total = sum(
        item.subtotal for item in cart_items
    )

    reward_profile, created = RewardProfile.objects.get_or_create(
        user=request.user
    )

    if request.method == "POST":

        name = request.POST.get('name')
        phone = request.POST.get('phone')
        email = request.POST.get('email')
        address = request.POST.get('address')
        payment_method = request.POST.get('payment_method')

        use_points = (
            request.POST.get('use_points') == 'yes'
        )

        gift_card_code = request.POST.get(
            'gift_card_code',
            ''
        ).strip()

        if not all([name, phone, email, address]):

            messages.error(
                request,
                "Please fill all delivery details!"
            )

            return redirect('checkout')

        if payment_method not in ['COD', 'Online']:

            messages.error(
                request,
                "Select a valid payment method!"
            )

            return redirect('checkout')

        try:

            with transaction.atomic():

                locked_items = list(
                    CartItem.objects.select_related(
                        'product'
                    ).all()
                )

                if not locked_items:

                    raise ValueError(
                        "Your cart is empty!"
                    )

                total = 0

                for item in locked_items:

                    product = Product.objects.select_for_update().get(
                        id=item.product_id
                    )

                    if product.is_expired or product.stock < item.quantity:

                        raise ValueError(
                            f"{product.name} is unavailable or has insufficient stock."
                        )

                    total += (
                        product.discounted_price * item.quantity
                    )

                # REWARD POINT DISCOUNT

                points_used = 0
                points_discount = 0

                reward_profile = RewardProfile.objects.select_for_update().get(
                    user=request.user
                )

                if use_points:

                    points_used = min(
                        reward_profile.points,
                        int(total)
                    )

                    points_discount = points_used

                remaining_total = max(
                    0,
                    total - points_discount
                )

                # GIFT CARD DISCOUNT

                gift_card = None
                gift_card_discount = 0

                if gift_card_code:

                    gift_card = GiftCard.objects.select_for_update().filter(
                        code__iexact=gift_card_code,
                        is_active=True
                    ).first()

                    if gift_card is None:

                        raise ValueError(
                            "Invalid Gift Card Code!"
                        )

                    if gift_card.balance <= 0:

                        raise ValueError(
                            "This Gift Card has no balance!"
                        )

                    gift_card_discount = min(
                        gift_card.balance,
                        remaining_total
                    )

                final_total = max(
                    0,
                    remaining_total - gift_card_discount
                )

                # CREATE ORDER

                order = Order.objects.create(
                    user=request.user,
                    name=name,
                    phone=phone,
                    email=email,
                    address=address,
                    total_amount=final_total,
                    payment_method=payment_method,
                    payment_status="Pending"
                )

                # CREATE ORDER ITEMS AND UPDATE STOCK

                for item in locked_items:

                    product = Product.objects.select_for_update().get(
                        id=item.product_id
                    )

                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=item.quantity,
                        price=product.discounted_price
                    )

                    product.stock -= item.quantity
                    product.save()

                # DEDUCT REWARD POINTS

                if points_used > 0:

                    reward_profile.points -= points_used
                    reward_profile.save()

                    RewardTransaction.objects.create(
                        user=request.user,
                        points=-points_used,
                        transaction_type="Redeemed",
                        description=f"Redeemed for Order #{order.id}"
                    )

                # DEDUCT GIFT CARD BALANCE

                if gift_card and gift_card_discount > 0:

                    gift_card.balance -= gift_card_discount

                    if gift_card.balance <= 0:

                        gift_card.balance = 0
                        gift_card.is_active = False

                    gift_card.save(
                        update_fields=[
                            'balance',
                            'is_active'
                        ]
                    )

                # CLEAR CART

                CartItem.objects.filter(
                    id__in=[
                        item.id for item in locked_items
                    ]
                ).delete()

            if payment_method == "Online":

                return redirect(
                    'demo_payment',
                    order_id=order.id
                )

            return redirect(
                'order_success',
                order_id=order.id
            )

        except ValueError as error:

            messages.error(
                request,
                str(error)
            )

            return redirect('checkout')

    return render(request, 'checkout.html', {
        'cart_items': cart_items,
        'total': total,
        'reward_profile': reward_profile
    })


# DEMO PAYMENT

@login_required(login_url='login')
def demo_payment(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    if request.method == "POST":

        order.payment_status = "Paid"

        order.save(
            update_fields=['payment_status']
        )

        award_order_points(order)

        messages.success(
            request,
            "Demo Payment Successful!"
        )

        return redirect(
            'order_success',
            order_id=order.id
        )

    return render(request, 'demo_payment.html', {
        'order': order
    })


# ORDER SUCCESS

@login_required(login_url='login')
def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    if order.payment_status == "Paid" or order.payment_method == "COD":

        award_order_points(order)

    earned_transaction = RewardTransaction.objects.filter(
        user=request.user,
        transaction_type="Earned",
        description=f"Order #{order.id} reward points"
    ).first()

    earned_points = (
        earned_transaction.points
        if earned_transaction else 0
    )

    reward_profile, created = RewardProfile.objects.get_or_create(
        user=request.user
    )

    return render(request, 'order_success.html', {
        'order': order,
        'earned_points': earned_points,
        'reward_profile': reward_profile
    })


# DOWNLOAD DIGITAL INVOICE

@login_required(login_url='login')
def download_invoice(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    if order.payment_status != "Paid":

        messages.error(
            request,
            "Invoice is available only after successful payment."
        )

        return redirect(
            'order_success',
            order_id=order.id
        )

    invoice, created = Invoice.objects.get_or_create(
        order=order,
        defaults={
            'invoice_number': f'SM-{order.id:06d}'
        }
    )

    if invoice.pdf_file:

        with invoice.pdf_file.open('rb') as file:
            pdf_data = file.read()

    else:

        buffer = BytesIO()

        document = SimpleDocTemplate(
            buffer,
            pagesize=A4
        )

        styles = getSampleStyleSheet()

        elements = []

        elements.append(
            Paragraph("SUPERMART", styles['Title'])
        )

        elements.append(
            Paragraph("Digital Invoice", styles['Heading2'])
        )

        elements.append(
            Spacer(1, 20)
        )

        elements.append(
            Paragraph(
                f"Invoice Number: {invoice.invoice_number}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"Order ID: {order.id}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"Date: {order.order_date.strftime('%d-%m-%Y')}",
                styles['Normal']
            )
        )

        elements.append(
            Spacer(1, 15)
        )

        elements.append(
            Paragraph(
                "Customer Details",
                styles['Heading2']
            )
        )

        elements.append(
            Paragraph(
                f"Name: {order.name}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"Phone: {order.phone}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"Email: {order.email}",
                styles['Normal']
            )
        )

        elements.append(
            Paragraph(
                f"Address: {order.address}",
                styles['Normal']
            )
        )

        elements.append(
            Spacer(1, 20)
        )

        data = [
            ['Product', 'Quantity', 'Price', 'Subtotal']
        ]

        for item in order.items.all():

            data.append([
                item.product.name,
                str(item.quantity),
                f"Rs. {item.price:.2f}",
                f"Rs. {item.price * item.quantity:.2f}"
            ])

        data.append([
            '',
            '',
            'Total',
            f"Rs. {order.total_amount:.2f}"
        ])

        table = Table(
            data,
            repeatRows=1
        )

        table.setStyle(
            TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 1, colors.grey),
                ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
                ('PADDING', (0, 0), (-1, -1), 8),
                ('BACKGROUND', (0, -1), (-1, -1), colors.lightgrey),
            ])
        )

        elements.append(table)

        elements.append(
            Spacer(1, 25)
        )

        elements.append(
            Paragraph(
                "Thank you for shopping with SuperMart!",
                styles['Heading3']
            )
        )

        document.build(elements)

        pdf_data = buffer.getvalue()

        invoice.pdf_file.save(
            f'{invoice.invoice_number}.pdf',
            ContentFile(pdf_data),
            save=True
        )

    response = HttpResponse(
        pdf_data,
        content_type='application/pdf'
    )

    response['Content-Disposition'] = (
        f'attachment; filename="{invoice.invoice_number}.pdf"'
    )

    return response
