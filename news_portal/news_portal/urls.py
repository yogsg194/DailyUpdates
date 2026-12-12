"""
URL configuration for news_portal project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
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
from django.contrib import admin
from django.conf.urls.static import static
from django.urls import path,include
from . import settings
from news_app import views

from news_app.services.ai import endpoint

urlpatterns = [
 path('healthz/', views.health, name='health'),
 path('post/<int:pk>/', views.blog_detail, name='post'),
 path('api/ai/chat/', endpoint, {'mode':'chat'}),
 path('api/ai/summarize/', endpoint, {'mode':'summarize'}),
 path('api/ai/briefing/', endpoint, {'mode':'briefing'}),
 path('api/ai/briefing/refresh/', endpoint, {'mode':'refresh'}),
 path('admin/', admin.site.urls),
 path("",views.home,name="home"),
 path("weather",views.weather,name="weather"),
 path("login",views.login,name="login"),
 path("blog",views.blog,name="blog"),
 path("stories",views.stories,name="news_categories"),
 path("signup",views.signup,name="signup"),
 path('logout/', views.logout, name='logout'),
 path("category/<str:category>/", views.category_news, name="category_news"),
 path('live/update/', views.live_update, name='live_update'),
 path('live/', views.live_stream, name='live'),
 path('blog/<str:title>/', views.blog_detail, name='blog_detail'),
 #path("language",views.language,name="language"),
 path('accounts/', include('allauth.urls')),

]+static(settings.MEDIA_URL,document_root=settings.MEDIA_ROOT)
