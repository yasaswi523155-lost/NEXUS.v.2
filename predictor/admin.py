from django.contrib import admin
from .models import Prediction

@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "risk_level", "probability", "weather", "light", "speed_limit", "created_at")
    list_filter = ("risk_level", "weather", "light", "area_type")
    search_fields = ("user__username",)
