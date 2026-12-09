"""URL patterns for payment checkout and receipts."""

from django.urls import path

from payments.views import PaymentCheckoutView, PaymentReceiptView

app_name = "payments"

urlpatterns = [
    path("<int:appointment_pk>/checkout/", PaymentCheckoutView.as_view(), name="checkout"),
    path("<int:appointment_pk>/receipt/", PaymentReceiptView.as_view(), name="receipt"),
]
