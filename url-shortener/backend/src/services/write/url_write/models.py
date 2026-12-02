from django.db import models
from django.db.models.functions import Now


class URL(models.Model):
    short_code = models.CharField(max_length=8, primary_key=True)
    original_url = models.TextField(unique=True)
    created_at = models.DateTimeField(db_default=Now())
    expired_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "urls"
        managed = False
