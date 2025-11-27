from django.contrib import admin
from .models import (
    Supplier, RawMaterial, Batch, Warehouse,
    Receipt, ReceiptLine,
    Issue, IssueLine,
    Adjustment, AdjustmentLine,
    StockMovement
)

# ---------- Masters ----------
@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "created_at", "updated_at")
    search_fields = ("code", "name")

@admin.register(RawMaterial)
class RawMaterialAdmin(admin.ModelAdmin):
    list_display = ("sku", "code", "name", "uom")
    search_fields = ("sku", "name", "code")
    list_filter = ("uom",)
    filter_horizontal = ("suppliers",)

@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")

@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ("raw_material", "lot_code", "mfg_date", "exp_date")
    search_fields = ("lot_code", "raw_material__name", "raw_material__sku")
    list_filter = ("mfg_date", "exp_date", "raw_material__name")

# ---------- Inlines ----------
class ReceiptLineInline(admin.TabularInline):
    model = ReceiptLine
    extra = 0

class IssueLineInline(admin.TabularInline):
    model = IssueLine
    extra = 0

class AdjustmentLineInline(admin.TabularInline):
    model = AdjustmentLine
    extra = 0

# ---------- Documents ----------
@admin.register(Receipt)
class ReceiptAdmin(admin.ModelAdmin):
    list_display = ("doc_no", "doc_date", "warehouse", "supplier_name")
    date_hierarchy = "doc_date"
    inlines = [ReceiptLineInline]
    search_fields = ("doc_no", "supplier_name")
    list_filter = ("warehouse",)

@admin.register(Issue)
class IssueAdmin(admin.ModelAdmin):
    list_display = ("doc_no", "doc_date", "warehouse", "reason")
    date_hierarchy = "doc_date"
    inlines = [IssueLineInline]
    search_fields = ("doc_no", "reason")
    list_filter = ("warehouse", "reason")

@admin.register(Adjustment)
class AdjustmentAdmin(admin.ModelAdmin):
    list_display = ("doc_no", "doc_date", "warehouse", "reason", "approved_by")
    date_hierarchy = "doc_date"
    inlines = [AdjustmentLineInline]
    search_fields = ("doc_no", "reason", "approved_by")
    list_filter = ("warehouse", "reason")

# ---------- Stock Ledger ----------
@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        "doc_date", "doc_no", "move_type",
        "raw_material", "batch", "warehouse", "qty", "unit_cost"
    )
    list_filter = ("move_type", "warehouse", "raw_material")
    date_hierarchy = "doc_date"
    search_fields = ("doc_no", "raw_material__name", "batch__lot_code")
    readonly_fields = [f.name for f in StockMovement._meta.fields]

    # prevent editing ledger entries
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
