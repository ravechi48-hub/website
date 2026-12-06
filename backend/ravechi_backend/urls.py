from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from products.media_views import stored_file
from django.conf.urls.static import static

admin.site.site_header = "Ravechi Enterprises Admin"
admin.site.site_title = "Ravechi Products Portal"
admin.site.index_title = "Product & Inventory Management"

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('products.urls')),
    path('media/<path:name>', stored_file, name='stored-file'),
]

if settings.DEBUG:
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
