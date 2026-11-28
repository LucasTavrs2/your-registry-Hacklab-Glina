from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # Telas do cartório, na raiz do site.
    # Registry screens, at the site root.
    path('', include('cartorio.urls')),
]