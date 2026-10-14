"""
URL configuration for nidec_aql_web project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django import views
from django.contrib import admin
from django.urls import include, path 
urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('main.urls')),
    path('listado/', include('listado.urls')),
    path('modulo_principal/', include('modulo_principal.urls')),
    path('registro_inspeccion/', include('registro_inspeccion.urls')),
    path('recepcion/', include('recepcion.urls')),
]

