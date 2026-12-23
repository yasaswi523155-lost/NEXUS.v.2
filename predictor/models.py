from django.conf import settings
from django.db import models

class Prediction(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="predictions")
    weather = models.CharField(max_length=30)
    road_type = models.CharField(max_length=40)
    light = models.CharField(max_length=30)
    vehicle_type = models.CharField(max_length=40)
    area_type = models.CharField(max_length=20)
    speed_limit = models.PositiveSmallIntegerField()
    hour = models.PositiveSmallIntegerField()
    probability = models.FloatField()
    risk_level = models.CharField(max_length=10)
    factors = models.JSONField(default=list)
    recommendations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user} - {self.risk_level} ({self.probability:.0%})"
