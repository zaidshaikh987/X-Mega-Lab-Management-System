"""URL patterns for payment checkout, transaction history, and PDF receipts."""

from django.urls import path

from payments.views import (
    PatientPaymentHistoryView,
    PaymentCheckoutView,
    PaymentReceiptPdfView,
    PaymentReceiptView,
)

app_name = "payments"

urlpatterns = [
    path("history/", PatientPaymentHistoryView.as_view(), name="history"),
    path("<int:appointment_pk>/checkout/", PaymentCheckoutView.as_view(), name="checkout"),
    path("<int:appointment_pk>/receipt/", PaymentReceiptView.as_view(), name="receipt"),
    path("<int:appointment_pk>/receipt/pdf/", PaymentReceiptPdfView.as_view(), name="receipt_pdf"),
]
