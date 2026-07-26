from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import cache_page
from django.views.generic import (CreateView, DeleteView, DetailView, ListView,
                                  UpdateView)

from .models import Client, Mailing, MailingAttempt, Message


def is_manager(user):
    """Проверяет, состоит ли пользователь в группе 'Менеджер'."""
    return user.groups.filter(name="Менеджер").exists()


@cache_page(60 * 5)  # 5 минут
@login_required
def index(request):
    """Главная страница со статистикой."""
    now = timezone.now()

    total_mailings = Mailing.objects.filter(created_by=request.user).count()

    active_mailings = Mailing.objects.filter(
        created_by=request.user, start_time__lte=now, end_time__gte=now
    ).count()

    unique_clients = Client.objects.filter(created_by=request.user).count()

    context = {
        "total_mailings": total_mailings,
        "active_mailings": active_mailings,
        "unique_clients": unique_clients,
    }
    return render(request, "mail_service/index.html", context)


class ClientListView(LoginRequiredMixin, ListView):
    model = Client
    template_name = "mail_service/client_list.html"
    context_object_name = "clients"

    def get_queryset(self):
        if is_manager(self.request.user):
            return Client.objects.all()  # Менеджер видит всех клиентов
        return Client.objects.filter(created_by=self.request.user)


class ClientCreateView(LoginRequiredMixin, CreateView):
    model = Client
    fields = ["email", "full_name", "comment"]
    template_name = "mail_service/client_form.html"
    success_url = reverse_lazy("mail_service:client_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class ClientUpdateView(LoginRequiredMixin, UpdateView):
    model = Client
    fields = ["email", "full_name", "comment"]
    template_name = "mail_service/client_form.html"
    success_url = reverse_lazy("mail_service:client_list")

    def get_queryset(self):
        return Client.objects.filter(created_by=self.request.user)


class ClientDeleteView(LoginRequiredMixin, DeleteView):
    model = Client
    template_name = "mail_service/client_confirm_delete.html"
    success_url = reverse_lazy("mail_service:client_list")

    def get_queryset(self):
        return Client.objects.filter(created_by=self.request.user)


class MessageListView(LoginRequiredMixin, ListView):
    model = Message
    template_name = "mail_service/message_list.html"
    context_object_name = "messages"

    def get_queryset(self):
        if is_manager(self.request.user):
            return Message.objects.all()  # Менеджер видит список всех писем
        return Message.objects.filter(created_by=self.request.user)


class MessageCreateView(LoginRequiredMixin, CreateView):
    model = Message
    fields = ["subject", "body"]
    template_name = "mail_service/message_form.html"
    success_url = reverse_lazy("mail_service:message_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class MessageUpdateView(LoginRequiredMixin, UpdateView):
    model = Message
    fields = ["subject", "body"]
    template_name = "mail_service/message_form.html"
    success_url = reverse_lazy("mail_service:message_list")

    def get_queryset(self):
        return Message.objects.filter(created_by=self.request.user)


class MessageDeleteView(LoginRequiredMixin, DeleteView):
    model = Message
    template_name = "mail_service/message_confirm_delete.html"
    success_url = reverse_lazy("mail_service:message_list")

    def get_queryset(self):
        return Message.objects.filter(created_by=self.request.user)


class MailingListView(LoginRequiredMixin, ListView):
    model = Mailing
    template_name = "mail_service/mailing_list.html"
    context_object_name = "mailings"

    def get_queryset(self):
        if is_manager(self.request.user):
            return Mailing.objects.all()  # Менеджер видит все рассылки
        return Mailing.objects.filter(created_by=self.request.user)


class MailingCreateView(LoginRequiredMixin, CreateView):
    model = Mailing
    fields = ["start_time", "end_time", "message", "recipients"]
    template_name = "mail_service/mailing_form.html"
    success_url = reverse_lazy("mail_service:mailing_list")

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class MailingUpdateView(LoginRequiredMixin, UpdateView):
    model = Mailing
    fields = ["start_time", "end_time", "message", "recipients"]
    template_name = "mail_service/mailing_form.html"
    success_url = reverse_lazy("mail_service:mailing_list")

    def get_queryset(self):
        return Mailing.objects.filter(created_by=self.request.user)


class MailingDetailView(LoginRequiredMixin, DetailView):
    """Просмотр одной рассылки с обновлением статуса"""

    model = Mailing
    template_name = "mail_service/mailing_detail.html"
    context_object_name = "mailing"

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        obj.update_status()  # ← обновляем статус при просмотре
        return obj


class MailingDeleteView(LoginRequiredMixin, DeleteView):
    model = Mailing
    template_name = "mail_service/mailing_confirm_delete.html"
    success_url = reverse_lazy("mail_service:mailing_list")

    def get_queryset(self):
        return Mailing.objects.filter(created_by=self.request.user)


@login_required
def send_mailing(request, pk):
    """Ручной запуск рассылки"""
    mailing = get_object_or_404(Mailing, pk=pk, created_by=request.user)
    now = timezone.now()

    # Проверка: можно ли отправлять
    if not (mailing.start_time <= now <= mailing.end_time):
        messages.error(
            request,
            "Рассылка не может быть отправлена: текущее время вне разрешённого диапазона.",
        )
        return redirect("mail_service:mailing_list")

    # Отправка писем
    for client in mailing.recipients.all():
        try:
            send_mail(
                subject=mailing.message.subject,
                message=mailing.message.body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[client.email],
                fail_silently=False,
            )
            MailingAttempt.objects.create(
                mailing=mailing, client=client, status="success", server_response="OK"
            )
        except Exception as e:
            MailingAttempt.objects.create(
                mailing=mailing, client=client, status="failed", server_response=str(e)
            )

    # Обновляем статус после отправки
    mailing.update_status()
    messages.success(request, f"Рассылка #{pk} успешно отправлена!")
    return redirect("mail_service:mailing_list")
