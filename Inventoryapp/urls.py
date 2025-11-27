from django.urls import path
from . import views

app_name = "porkflow"

urlpatterns = [
    path("", views.home, name="home"),

    path("receipt/new/", views.receipt_create, name="receipt_create"),
    path("receipts/", views.ReceiptListView.as_view(), name="receipt_list"),

    path("issue/new/", views.issue_create, name="issue_create"),
    path("issues/", views.IssueListView.as_view(), name="issue_list"),

    path("adjustment/new/", views.adjustment_create, name="adjustment_create"),
    path("adjustments/", views.AdjustmentListView.as_view(), name="adjustment_list"),

    path("ledger/", views.StockMovementListView.as_view(), name="ledger"),
    path("onhand/", views.OnHandListView.as_view(), name="onhand"),
    
]
