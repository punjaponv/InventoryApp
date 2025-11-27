# forms.py (replace previous classes or just add the mixin + update base classes)

from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory

from .models import (
    Supplier, RawMaterial, Warehouse, Batch,
    Receipt, ReceiptLine,
    Issue, IssueLine,
    Adjustment, AdjustmentLine,
)

# ---------- Bootstrap mixin ----------
class BootstrapFormMixin:
    """
    Adds Bootstrap classes to all fields automatically:
    - Selects -> 'form-select'
    - Others  -> 'form-control'
    """
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for f in self.fields.values():
            css = f.widget.attrs.get("class", "")
            if getattr(f.widget, "input_type", None) in ("checkbox", "radio"):
                # leave checkbox/radio alone (Bootstrap handles differently)
                continue
            if f.widget.__class__.__name__ in ("Select", "SelectMultiple"):
                f.widget.attrs["class"] = (css + " form-select").strip()
            else:
                f.widget.attrs["class"] = (css + " form-control").strip()

# ---------- Master forms ----------
class SupplierForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Supplier
        fields = ["code", "name"]

class RawMaterialForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = RawMaterial
        fields = ["sku", "code", "name", "uom", "suppliers"]

class WarehouseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Warehouse
        fields = ["code", "name"]

class BatchForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Batch
        fields = ["raw_material", "lot_code", "mfg_date", "exp_date"]

# ---------- Validators ----------
def validate_positive_decimal(value, field_name="quantity"):
    try:
        if Decimal(value) <= 0:
            raise ValidationError(f"{field_name} must be greater than 0.")
    except (TypeError, ValueError, ArithmeticError):
        raise ValidationError(f"Invalid {field_name} value.")

def validate_batch_matches_material(batch, raw_material):
    if batch and raw_material and batch.raw_material_id != raw_material.id:
        raise ValidationError("Selected batch does not belong to the chosen raw material.")

# ---------- Receipt ----------
class ReceiptForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Receipt
        fields = ["doc_no", "doc_date", "warehouse", "supplier_name", "note"]

class ReceiptLineForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ReceiptLine
        fields = ["raw_material", "batch", "qty", "unit_cost"]

    def clean_qty(self):
        qty = self.cleaned_data.get("qty")
        validate_positive_decimal(qty, "qty")
        return qty

    def clean(self):
        cleaned = super().clean()
        raw_material = cleaned.get("raw_material")
        batch = cleaned.get("batch")
        if batch and raw_material:
            validate_batch_matches_material(batch, raw_material)
        return cleaned

ReceiptLineFormSet = inlineformset_factory(
    Receipt, ReceiptLine,
    form=ReceiptLineForm,
    extra=1, can_delete=True,
)

# ---------- Issue ----------
class IssueForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Issue
        fields = ["doc_no", "doc_date", "warehouse", "reason", "note"]

class IssueLineForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = IssueLine
        fields = ["raw_material", "batch", "qty"]

    def clean_qty(self):
        qty = self.cleaned_data.get("qty")
        validate_positive_decimal(qty, "qty")
        return qty

    def clean(self):
        cleaned = super().clean()
        raw_material = cleaned.get("raw_material")
        batch = cleaned.get("batch")
        if batch and raw_material:
            validate_batch_matches_material(batch, raw_material)
        return cleaned

IssueLineFormSet = inlineformset_factory(
    Issue, IssueLine,
    form=IssueLineForm,
    extra=1, can_delete=True,
)

# ---------- Adjustment ----------
class AdjustmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Adjustment
        fields = ["doc_no", "doc_date", "warehouse", "reason", "approved_by", "note"]

class AdjustmentLineForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = AdjustmentLine
        fields = ["raw_material", "batch", "qty", "reason"]

    def clean_qty(self):
        qty = self.cleaned_data.get("qty")
        try:
            if Decimal(qty) == 0:
                raise ValidationError("qty cannot be zero.")
        except (TypeError, ValueError, ArithmeticError):
            raise ValidationError("Invalid qty value.")
        return qty

    def clean(self):
        cleaned = super().clean()
        raw_material = cleaned.get("raw_material")
        batch = cleaned.get("batch")
        if batch and raw_material:
            validate_batch_matches_material(batch, raw_material)
        return cleaned

AdjustmentLineFormSet = inlineformset_factory(
    Adjustment, AdjustmentLine,
    form=AdjustmentLineForm,
    extra=1, can_delete=True,
)
