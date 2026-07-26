from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone


class Client(models.Model):
    """Модель получателя рассылки."""

    email = models.EmailField(unique=True, verbose_name="Email")
    full_name = models.CharField(max_length=255, verbose_name="Ф. И. О.")
    comment = models.TextField(blank=True, verbose_name="Комментарий")
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name="Создан"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    class Meta:
        verbose_name = "Клиент"
        verbose_name_plural = "Клиенты"

    def __str__(self):
        return self.email


class Message(models.Model):
    """Модель сообщения (шаблон письма)."""

    subject = models.CharField(max_length=255, verbose_name="Тема письма")
    body = models.TextField(verbose_name="Тело письма")
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name="Создано"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата обновления")

    class Meta:
        verbose_name = "Письмо"
        verbose_name_plural = "Письма"

    def __str__(self):
        return self.subject


class Mailing(models.Model):
    """Модель рассылки."""

    STATUS_CHOICES = [
        ("created", "Создана"),
        ("started", "Запущена"),
        ("completed", "Завершена"),
    ]

    start_time = models.DateTimeField(verbose_name="Дата и время начала")
    end_time = models.DateTimeField(verbose_name="Дата и время окончания")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="created", verbose_name="Статус"
    )
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, verbose_name="Сообщение"
    )
    recipients = models.ManyToManyField(Client, verbose_name="Получатели")
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name="Создал"
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Дата создания")

    def update_status(self):
        """Обновляет статус в БД, если он изменился."""
        new_status = self.get_status()
        if self.status != new_status:
            self.status = new_status
            self.save(update_fields=["status"])

    class Meta:
        verbose_name = "Рассылка"
        verbose_name_plural = "Рассылки"

    def __str__(self):
        return f"Рассылка #{self.id} - {self.message.subject}"

    def clean(self):
        """Валидация дат."""
        if self.start_time and self.end_time:
            if self.pk is None and self.start_time < timezone.now():
                raise ValidationError(
                    {"start_time": "Дата начала не может быть в прошлом."}
                )
            if self.start_time >= self.end_time:
                raise ValidationError(
                    {"start_time": "Дата начала должна быть раньше даты окончания."}
                )

    def get_status(self):
        """Динамическое вычисление статуса."""
        now = timezone.now()
        if now < self.start_time:
            return "created"
        elif self.start_time <= now <= self.end_time:
            return "started"
        else:
            return "completed"

    def save(self, *args, **kwargs):
        """Автоматическое обновление статуса при сохранении."""
        self.status = self.get_status()
        super().save(*args, **kwargs)


class MailingAttempt(models.Model):
    """Модель попытки отправки."""

    STATUS_CHOICES = [
        ("success", "Успешно"),
        ("failed", "Не успешно"),
    ]

    mailing = models.ForeignKey(
        Mailing, on_delete=models.CASCADE, verbose_name="Рассылка"
    )
    client = models.ForeignKey(Client, on_delete=models.CASCADE, verbose_name="Клиент")
    attempt_time = models.DateTimeField(
        auto_now_add=True, verbose_name="Дата и время попытки"
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, verbose_name="Статус"
    )
    server_response = models.TextField(
        blank=True, verbose_name="Ответ почтового сервера"
    )

    class Meta:
        verbose_name = "Попытка рассылки"
        verbose_name_plural = "Попытки рассылок"

    def __str__(self):
        return f"Попытка #{self.id} - {self.get_status_display()}"
