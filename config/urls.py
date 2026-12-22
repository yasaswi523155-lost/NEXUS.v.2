from django.contrib import admin
from django.urls import path, include

admin.site.site_header = "NEXUS"
admin.site.site_title = "NEXUS Administration"
admin.site.index_title = "System management"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("predictor.urls")),
]
