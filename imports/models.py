from django.db import models
from django.conf import settings
import uuid

# status choices depicts the lifecycle of the imported file. A session is created when the file is uploaded, anomalies get surfaced and user can decide to skip or accept them. So the reasonable choices would be: imported, rejected, skipped
SESSION_STATUS_CHOICES = [
    ("processing", "Processing"),
    ("needs_review", "Needs Review"),
    ("completed", "Completed"),
]

ROW_STATUS_CHOICES = [
    ("imported", "Imported"),
    ("pending_review", "Pending Review"),
    ("skipped", "Skipped"),
    ("rejected", "Rejected"),
]

DECISION_CHOICES = [
    ("pending", "Pending"),
    ("approved", "Approved"),
    ("rejected", "Rejected"),
]

class ImportSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    filename = models.CharField(max_length=255)
    group = models.ForeignKey("groups.Group", on_delete=models.CASCADE, related_name="import_sessions")
    imported_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=SESSION_STATUS_CHOICES, default="processing")
    total_rows = models.IntegerField(default=0)
    imported_rows = models.IntegerField(default=0)
    rejected_rows = models.IntegerField(default=0)
    flagged_count = models.IntegerField(default=0)
    skipped_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "import_sessions"
    

class ImportRow(models.Model):
    # one row per csv line , a json snapshot of what actually was in the file and where it ended up
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(ImportSession, on_delete=models.CASCADE, related_name="rows")
    original_row = models.JSONField()
    status = models.CharField(max_length=20, choices=ROW_STATUS_CHOICES, default="pending_review")
    resolved_expense = models.ForeignKey("expenses.Expense", on_delete=models.SET_NULL, null=True, blank=True)
    resolved_settlement = models.ForeignKey("expenses.Settlement", on_delete=models.SET_NULL, null=True, blank=True)
    error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        db_table = "import_rows"
    
    # JSONField is the Postgres JSONB type under the hood, schema-less storage for exactly this "preserve the original, however messy" use case

class ImportAnomaly(models.Model):
    # one row per anomaly detected in an ImportRow
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    import_row = models.ForeignKey(ImportRow, on_delete=models.CASCADE, related_name="anomalies")
    anomaly_type = models.CharField(max_length=50)
    description = models.TextField()
    suggested_action = models.CharField(max_length=255)
    user_decision = models.CharField(max_length=20, choices=DECISION_CHOICES, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "import_anomalies"