from django.db import models
from django.contrib.auth.models import User
import random
from django.utils import timezone
from datetime import timedelta

class UploadedFile(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True)
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to='uploads/')
    file_type = models.CharField(max_length=10)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    
    extracted_text = models.TextField(blank=True, null=True)
    summary = models.TextField(blank=True, null=True)
    quiz_data=models.JSONField(default=list, blank=True)
    flashcards_data=models.JSONField(null=True, blank=True)
    key_points_data = models.JSONField(null=True, blank=True)
    
    def _str_(self):
        return self.title

    summary_viewed = models.BooleanField(default=False)
    quiz_score = models.IntegerField(default=0)  # 0 se 10 tak
    flashcards_viewed = models.BooleanField(default=False)

    @property
    def progress_percent(self):
        total = 0
        if self.summary_viewed:
            total += 30
        # Quiz ka 40% - score ke hisaab se
        total += int((self.quiz_score / 10) * 40)
        if self.flashcards_viewed:
            total += 30
        return total



class PasswordOTP(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6)
    created_at = models.DateTimeField(auto_now_add=True)
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        # 5 minute me expire
        return timezone.now() > self.created_at + timedelta(minutes=5)

    def _str_(self):
        return f"{self.user.email} - {self.otp}"
# Create your models here.
