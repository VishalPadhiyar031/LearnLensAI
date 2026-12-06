from django.contrib import admin
from django.contrib.auth.models import User
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import UploadedFile

# Custom Admin for User - Hide Last Name field
class CustomUserAdmin(BaseUserAdmin):
    # Columns to show in the user list - Last Name is removed
    list_display = ('username', 'email', 'first_name', 'is_staff', 'is_active')

    # Fields to show when editing a user - Last Name is removed
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Personal Info', {'fields': ('first_name', 'email')}),
        ('Permissions', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Important Dates', {'fields': ('last_login', 'date_joined')}),
    )

    # Fields to show when creating a new user
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('username', 'email', 'first_name', 'password1', 'password2'),
        }),
    )

# Replace default User Admin with Custom Admin
admin.site.unregister(User)
admin.site.register(User, CustomUserAdmin)

  

@admin.register(UploadedFile)
class UploadedFileAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'file', 'uploaded_at')
    list_filter = ('uploaded_at', 'user')
    search_fields = ('user__username',)
    ordering = ('-uploaded_at',)