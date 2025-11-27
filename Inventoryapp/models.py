from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone

# ---------- Base ----------
class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)  # add null=True if migrating on existing data
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

# ---------- Masters ----------
class Supplier(TimeStampedModel):
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.code} - {self.name}"

class RawMaterial(TimeStampedModel):
    sku  = models.CharField(max_length=30, unique=True)    # add null=True temporarily if needed
    code = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=100)
    uom  = models.CharField(max_length=10, default='kg')
    suppliers = models.ManyToManyField(Supplier, related_name='raw_materials', blank=True)
    def __str__(self):
        return f"{self.sku} - {self.name}"

class Warehouse(TimeStampedModel):
    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.code} - {self.name}"

class Batch(TimeStampedModel):
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.PROTECT, related_name='batches')
    lot_code = models.CharField(max_length=50)
    mfg_date = models.DateField(null=True, blank=True)
    exp_date = models.DateField(null=True, blank=True)
    class Meta:
        unique_together = ("raw_material", "lot_code")
        indexes = [models.Index(fields=["raw_material", "lot_code"])]
    def __str__(self):
        return f"{self.raw_material.sku} | LOT {self.lot_code}"

# ---------- Document headers ----------
class DocumentBase(TimeStampedModel):
    doc_no   = models.CharField(max_length=30, unique=True)
    doc_date = models.DateTimeField(default=timezone.now)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    note = models.TextField(blank=True, default='')
    class Meta:
        abstract = True

class Receipt(DocumentBase):               # รับเข้า
    supplier_name = models.CharField(max_length=200, blank=True, default='')
    def __str__(self): return f"GRN {self.doc_no}"

class Issue(DocumentBase):                 # จ่ายออก
    reason = models.CharField(max_length=100, default='PRODUCTION')  # SALE/SCRAP/etc.
    def __str__(self): return f"ISS {self.doc_no}"

class Adjustment(DocumentBase):            # ปรับยอดจากการตรวจนับ/อื่นๆ
    reason = models.CharField(max_length=100, default='PHYSICAL_COUNT')
    approved_by = models.CharField(max_length=100, blank=True, default='')
    def __str__(self): return f"ADJ {self.doc_no}"

# ---------- Document lines ----------
class ReceiptLine(TimeStampedModel):
    receipt = models.ForeignKey(Receipt, on_delete=models.CASCADE, related_name='lines')
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    qty = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)

class IssueLine(TimeStampedModel):
    issue = models.ForeignKey(Issue, on_delete=models.CASCADE, related_name='lines')
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT)
    qty = models.DecimalField(max_digits=12, decimal_places=3, validators=[MinValueValidator(0)])

class AdjustmentLine(TimeStampedModel):
    adjustment = models.ForeignKey(Adjustment, on_delete=models.CASCADE, related_name='lines')
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT, null=True, blank=True)
    qty = models.DecimalField(max_digits=12, decimal_places=3)  # + เพิ่ม, - ลด
    reason = models.CharField(max_length=100, blank=True, default='')

# ---------- Immutable ledger ----------
class StockMovement(TimeStampedModel):
    IN, OUT = 'IN', 'OUT'
    MOVE_TYPES = [(IN, 'IN'), (OUT, 'OUT')]

    move_type = models.CharField(max_length=3, choices=MOVE_TYPES)
    raw_material = models.ForeignKey(RawMaterial, on_delete=models.PROTECT)
    batch = models.ForeignKey(Batch, on_delete=models.PROTECT, null=True, blank=True)
    warehouse = models.ForeignKey(Warehouse, on_delete=models.PROTECT)
    doc_no = models.CharField(max_length=30)
    doc_date = models.DateTimeField()
    qty = models.DecimalField(max_digits=12, decimal_places=3)     # OUT is negative
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    source_line_id = models.CharField(max_length=50, db_index=True, unique=True)  # e.g. GRN:<line_pk>, ISS:<line_pk>, ADJ:<line_pk>

    class Meta:
        indexes = [
            models.Index(fields=["raw_material", "batch", "warehouse", "doc_date", "id"]),
            models.Index(fields=["doc_no", "doc_date"]),
        ]
        constraints = [
            models.CheckConstraint(check=~models.Q(qty=0), name='qty_non_zero'),
        ]
