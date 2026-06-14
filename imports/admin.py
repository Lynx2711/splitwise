from django.contrib import admin

# Register your models here.
from .models import ImportSession, ImportRow, ImportAnomaly

admin.site.register(ImportSession)
admin.site.register(ImportRow)
admin.site.register(ImportAnomaly)