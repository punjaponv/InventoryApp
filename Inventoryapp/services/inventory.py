# porkflow/services/inventory.py
from decimal import Decimal
from dataclasses import dataclass
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from ..models import (
    RawMaterial, Batch, Warehouse,
    Receipt, ReceiptLine,
    Issue, IssueLine,
    Adjustment, AdjustmentLine,
    StockMovement,
)

class NegativeStockError(Exception):
    pass

class DuplicatePostError(Exception):
    pass

# ------------ helpers ------------
def _source_line_id(prefix: str, line_pk: int) -> str:
    return f"{prefix}:{line_pk}"

def get_on_hand(raw_material: RawMaterial, batch: Batch | None, warehouse: Warehouse, up_to=None) -> Decimal:
    qs = StockMovement.objects.filter(raw_material=raw_material, warehouse=warehouse)
    if batch:
        qs = qs.filter(batch=batch)
    else:
        qs = qs.filter(batch__isnull=True)
    if up_to:
        qs = qs.filter(doc_date__lte=up_to)
    total = qs.aggregate(total_qty=Sum("qty"))["total_qty"] or Decimal("0")
    return Decimal(total)

def _ensure_idempotent(source_line_id: str):
    if StockMovement.objects.filter(source_line_id=source_line_id).exists():
        raise DuplicatePostError(f"Already posted: {source_line_id}")

def _post_in(*, raw_material, batch, warehouse, doc_no, doc_date, qty, unit_cost, source_line_id):
    _ensure_idempotent(source_line_id)
    return StockMovement.objects.create(
        move_type=StockMovement.IN,
        raw_material=raw_material,
        batch=batch,
        warehouse=warehouse,
        doc_no=doc_no,
        doc_date=doc_date,
        qty=Decimal(qty),
        unit_cost=Decimal(unit_cost or 0),
        source_line_id=source_line_id,
    )

def _post_out(*, raw_material, batch, warehouse, doc_no, doc_date, qty, source_line_id):
    _ensure_idempotent(source_line_id)
    return StockMovement.objects.create(
        move_type=StockMovement.OUT,
        raw_material=raw_material,
        batch=batch,
        warehouse=warehouse,
        doc_no=doc_no,
        doc_date=doc_date,
        qty=Decimal(0) - Decimal(qty),  # store negative
        unit_cost=Decimal(0),
        source_line_id=source_line_id,
    )

# ------------ public API ------------
@transaction.atomic
def post_receipt(receipt: Receipt) -> int:
    """Create IN movements for all lines of a saved Receipt."""
    posted = 0
    for ln in receipt.lines.select_related("raw_material", "batch"):
        sid = _source_line_id("GRN", ln.pk)
        _post_in(
            raw_material=ln.raw_material,
            batch=ln.batch,
            warehouse=receipt.warehouse,
            doc_no=receipt.doc_no,
            doc_date=receipt.doc_date,
            qty=ln.qty,
            unit_cost=ln.unit_cost,
            source_line_id=sid,
        )
        posted += 1
    return posted

@transaction.atomic
def post_issue(issue: Issue, *, check_negative=True) -> int:
    """Create OUT movements for all lines of a saved Issue; optional no-negative check."""
    posted = 0
    # pre-check to fail fast in one tx
    if check_negative:
        for ln in issue.lines.select_related("raw_material", "batch"):
            on_hand = get_on_hand(ln.raw_material, ln.batch, issue.warehouse, up_to=issue.doc_date)
            if on_hand < ln.qty:
                raise NegativeStockError(
                    f"Insufficient stock for {ln.raw_material.sku} "
                    f"(lot={ln.batch.lot_code if ln.batch else '-'}) "
                    f"on_hand={on_hand} < issue={ln.qty}"
                )

    for ln in issue.lines.select_related("raw_material", "batch"):
        sid = _source_line_id("ISS", ln.pk)
        _post_out(
            raw_material=ln.raw_material,
            batch=ln.batch,
            warehouse=issue.warehouse,
            doc_no=issue.doc_no,
            doc_date=issue.doc_date,
            qty=ln.qty,
            source_line_id=sid,
        )
        posted += 1
    return posted

@transaction.atomic
def post_adjustment(adj: Adjustment, *, enforce_no_negative=True) -> int:
    """Create IN/OUT movements based on sign of qty in Adjustment lines."""
    posted = 0
    for ln in adj.lines.select_related("raw_material", "batch"):
        sid = _source_line_id("ADJ", ln.pk)
        if ln.qty > 0:
            _post_in(
                raw_material=ln.raw_material,
                batch=ln.batch,
                warehouse=adj.warehouse,
                doc_no=adj.doc_no,
                doc_date=adj.doc_date,
                qty=ln.qty,
                unit_cost=0,
                source_line_id=sid,
            )
        elif ln.qty < 0:
            if enforce_no_negative:
                on_hand = get_on_hand(ln.raw_material, ln.batch, adj.warehouse, up_to=adj.doc_date)
                if on_hand < abs(ln.qty):
                    raise NegativeStockError(
                        f"Adjustment OUT would go negative for {ln.raw_material.sku} "
                        f"(lot={ln.batch.lot_code if ln.batch else '-'}) "
                        f"on_hand={on_hand} < adj_out={abs(ln.qty)}"
                    )
            _post_out(
                raw_material=ln.raw_material,
                batch=ln.batch,
                warehouse=adj.warehouse,
                doc_no=adj.doc_no,
                doc_date=adj.doc_date,
                qty=abs(ln.qty),
                source_line_id=sid,
            )
        posted += 1
    return posted
