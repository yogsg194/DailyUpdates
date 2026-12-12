from django.contrib import admin
from .models import User, BlogPost
from .models import LiveStream
from .views import PostForm

@admin.register(LiveStream)
class LiveStreamAdmin(admin.ModelAdmin):
    list_display = ('title', 'created_at')
    
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('name', 'email')  # Show these fields in the admin panel
    search_fields = ('name', 'email')  # Enable search functionality
    list_filter = ('email',)  # Filter by email

@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    form = PostForm
    list_display = ('title', 'created_at')  # Show title and date
    search_fields = ('title',)  # Enable search by title
    list_filter = ('created_at',)  # Filter by created date
