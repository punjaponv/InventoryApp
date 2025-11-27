# porkflow/views.py
from django.shortcuts import render, redirect
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views.generic import ListView
from django.db import transaction
# imports at top
from django.db.models import Sum, F, Window

from .models import (
    Receipt, Issue, Adjustment, StockMovement
)
from .forms import (
    ReceiptForm, ReceiptLineFormSet,
    IssueForm, IssueLineFormSet,
    AdjustmentForm, AdjustmentLineFormSet,
)
from .services.inventory import (
    post_receipt, post_issue, post_adjustment, NegativeStockError
)

# --------------------------
# Home
# --------------------------
def home(request):
    return render(request, "porkflow/home.html")


# --------------------------
# Receipt
# --------------------------
@transaction.atomic
def receipt_create(request):
    form = ReceiptForm(request.POST or None)
    formset = ReceiptLineFormSet(request.POST or None)

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            receipt = form.save()
            lines = formset.save(commit=False)
            for ln in lines:
                ln.receipt = receipt
                ln.save()
            post_receipt(receipt)
            messages.success(request, f"Saved GRN {receipt.doc_no}")
            return redirect("porkflow:receipt_list")
        else:
            messages.error(request, "Please correct the errors below.")
    return render(request, "porkflow/receipt_form.html", {"form": form, "formset": formset})


class ReceiptListView(LoginRequiredMixin, ListView):
    model = Receipt
    template_name = "porkflow/receipt_list.html"
    context_object_name = "docs"
    paginate_by = 25
    ordering = ["-doc_date", "-id"]


# --------------------------
# Issue (no-negative enforced)
# --------------------------
@transaction.atomic
def issue_create(request):
    form = IssueForm(request.POST or None)
    formset = IssueLineFormSet(request.POST or None)

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            issue = form.save()
            lines = formset.save(commit=False)
            for ln in lines:
                ln.issue = issue
                ln.save()
            try:
                post_issue(issue, check_negative=True)
            except NegativeStockError as e:
                messages.error(request, str(e))
                # raising reverts the transaction; keep the user on the form
                raise
            messages.success(request, f"Saved ISSUE {issue.doc_no}")
            return redirect("porkflow:issue_list")
        else:
            messages.error(request, "Please correct the errors below.")
    return render(request, "porkflow/issue_form.html", {"form": form, "formset": formset})


class IssueListView(LoginRequiredMixin, ListView):
    model = Issue
    template_name = "porkflow/issue_list.html"
    context_object_name = "docs"
    paginate_by = 25
    ordering = ["-doc_date", "-id"]


# --------------------------
# Adjustment (+/- allowed)
# --------------------------
@transaction.atomic
def adjustment_create(request):
    form = AdjustmentForm(request.POST or None)
    formset = AdjustmentLineFormSet(request.POST or None)

    if request.method == "POST":
        if form.is_valid() and formset.is_valid():
            adj = form.save()
            lines = formset.save(commit=False)
            for ln in lines:
                ln.adjustment = adj
                ln.save()
            # enforce_no_negative=True prevents making stock negative via negative adjustments
            post_adjustment(adj, enforce_no_negative=True)
            messages.success(request, f"Saved ADJ {adj.doc_no}")
            return redirect("porkflow:adjustment_list")
        else:
            messages.error(request, "Please correct the errors below.")
    return render(request, "porkflow/adjustment_form.html", {"form": form, "formset": formset})


class AdjustmentListView(LoginRequiredMixin, ListView):
    model = Adjustment
    template_name = "porkflow/adjustment_list.html"
    context_object_name = "docs"
    paginate_by = 25
    ordering = ["-doc_date", "-id"]


# imports at top
from django.db.models import Sum, F, Window

class StockMovementListView(LoginRequiredMixin, ListView):
    model = StockMovement
    template_name = "porkflow/ledger_list.html"
    context_object_name = "rows"
    paginate_by = 50

    def get_queryset(self):
        # Running balance per (raw_material, batch, warehouse) in doc order
        return (
            StockMovement.objects
            .select_related("raw_material", "batch", "warehouse")
            .order_by("doc_date", "id")
            .annotate(
                running_balance=Window(
                    expression=Sum("qty"),
                    partition_by=[F("raw_material"), F("batch"), F("warehouse")],
                    order_by=[F("doc_date").asc(), F("id").asc()],
                )
            )
        )

class OnHandListView(LoginRequiredMixin, ListView):
    template_name = "porkflow/onhand_list.html"
    context_object_name = "rows"
    paginate_by = 100

    def get_queryset(self):
        # Optional “as_of” date filter ?as_of=2025-11-12
        as_of = self.request.GET.get("as_of")
        qs = StockMovement.objects.all()
        if as_of:
            # include movements up to 23:59:59 of as_of
            qs = qs.filter(doc_date__lte=f"{as_of} 23:59:59")

        return (
            qs.values("raw_material_id", "raw_material__name",
                      "batch_id", "batch__lot_code",
                      "warehouse_id", "warehouse__name")
              .annotate(on_hand=Sum("qty"))
              .filter(on_hand__isnull=False)
              .order_by("raw_material__name", "batch__lot_code", "warehouse__name")
        )