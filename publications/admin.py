from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import User
from .models import Faculty, Department, Profile, Publication, News, Feedback, ChatMessage
admin.site.site_header='Научные публикации РГЭУ РИНХ'
admin.site.site_title='Управление публикациями'
admin.site.index_title='Административная панель'
class ProfileInline(admin.StackedInline):
    model=Profile
    can_delete=False
    extra=0
class ExtendedUserAdmin(UserAdmin):
    inlines=[ProfileInline]
    list_display=['username','email','last_name','first_name','is_active','is_staff']
    list_filter=['profile__department__faculty__branch','profile__department__faculty','profile__department','is_active','is_staff','is_superuser','groups']
admin.site.unregister(User)
admin.site.register(User,ExtendedUserAdmin)
@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ['name', 'branch']
    list_filter = ['branch']

@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display=['name','faculty']
    list_filter=['faculty__branch','faculty']
    search_fields=['name']
@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display=['full_name','department']
    search_fields=['user__first_name','user__last_name','patronymic']
    list_filter=['department__faculty__branch','department__faculty','department']
@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    filter_horizontal = ['contributors']
    list_display=['title','author','department','kind','year','status','created_at']
    list_filter=['department__faculty__branch','department__faculty','department','status','kind','year','vak','rinc']
    class Media:
        js = ['js/indices.js']
    search_fields=['title','byline','author__username','author__last_name','abstract']
    readonly_fields=['created_at','updated_at','download_file']
    @admin.display(description='Скачать прикреплённый документ')
    def download_file(self,obj):
        if obj.pk and obj.file: return format_html('<a href="{}">Скачать файл</a>',reverse('download',args=[obj.pk]))
        return '—'
    actions=['approve','reject']
    @admin.action(description='Опубликовать выбранные работы')
    def approve(self,request,queryset):
        n=queryset.update(status=Publication.Status.PUBLISHED); self.message_user(request,f'Опубликовано: {n}',messages.SUCCESS)
    @admin.action(description='Отклонить выбранные работы')
    def reject(self,request,queryset):
        n=queryset.update(status=Publication.Status.REJECTED); self.message_user(request,f'Отклонено: {n}',messages.SUCCESS)
@admin.register(News)
class NewsAdmin(admin.ModelAdmin):
    list_display=['title','published','created_at']; list_filter=['published']; search_fields=['title','body']
@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display=['subject','name','email','created_at','handled']; list_filter=['handled']; search_fields=['subject','email','body']; readonly_fields=['created_at']; list_editable=['handled']
@admin.register(ChatMessage)
class ChatAdmin(admin.ModelAdmin):
    list_display=['owner','sender','created_at','body']; search_fields=['body','owner__username']; readonly_fields=['created_at']
