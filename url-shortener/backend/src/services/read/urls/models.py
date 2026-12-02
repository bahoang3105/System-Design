from django.db import models


class Url(models.Model):
    short_code = models.CharField(max_length=8, primary_key=True)
    original_url = models.TextField(unique=True)
    created_at = models.DateTimeField()
    expired_at = models.DateTimeField(null=True)

    class Meta:
        managed = False
        db_table = "urls"
