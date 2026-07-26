from django.contrib import admin

from .models import Client, Mailing, MailingAttempt, Message


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ["email", "full_name", "created_by", "created_at"]
    list_filter = ["created_by"]
    search_fields = ["email", "full_name"]


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ["subject", "created_by", "created_at"]
    list_filter = ["created_by"]
    search_fields = ["subject"]


@admin.register(Mailing)
class MailingAdmin(admin.ModelAdmin):
    list_display = ["id", "message", "status", "start_time", "end_time", "created_by"]
    list_filter = ["status", "created_by"]
    filter_horizontal = ["recipients"]
    readonly_fields = ["status"]
    fields = ["start_time", "end_time", "message", "recipients", "status", "created_by"]

    def save_model(self, request, obj, form, change):
        if not obj.pk:
            obj.created_by = request.user
        obj.save()


@admin.register(MailingAttempt)
class MailingAttemptAdmin(admin.ModelAdmin):
    list_display = ["id", "mailing", "client", "status", "attempt_time"]
    list_filter = ["status"]
    search_fields = ["mailing__message__subject"]
